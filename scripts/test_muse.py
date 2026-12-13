import sqlite3
import tempfile
import json
from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch
import muse


class Bridge(unittest.TestCase):
    @patch('muse.smtplib.SMTP_SSL')
    def test_command_flow(self, smtp):
        with tempfile.TemporaryDirectory() as directory, patch.object(muse, 'DATA', muse.Path(directory)), \
                patch.dict(muse.os.environ, MUSE_TO='agent@muse.ai', MUSE_GMAIL='test@gmail.com',
                           MUSE_APP_PASSWORD='test'), redirect_stdout(StringIO()):
            pdf = muse.DATA / 'sample.pdf'
            pdf.write_bytes(b'%PDF-test')
            info = dict(path=str(pdf), confirmed_by_user=True, sha256=muse.hashlib.sha256(pdf.read_bytes()).hexdigest())
            facts = dict(graduation='2030', degree='BS', availability='summer', work_authorization={},
                         sponsorship={}, relocation={}, robotics_terms=[], resumes={'swe': info})
            url = 'https://job-boards.greenhouse.io/example/jobs/123'
            job = dict(company='example', location_check='US', sources=['intern'], status='lead_only', lane='swe', url=url)
            for name, value in [('profile', facts), ('jobs', [job]), ('status', dict(checked_at=muse.datetime.now(muse.timezone.utc).isoformat()))]:
                (muse.DATA / (name + '.json')).write_text(json.dumps(value))
            def run(*args):
                with patch.object(muse.sys, 'argv', ['muse.py', *args]):
                    muse.main()
            guide = muse.DATA / 'RELAY.md'
            guide.write_text('x' * 4001)
            self.assertRaises(ValueError, run, 'preview')
            guide.write_text('- [ ] Check graduation window')
            run('preview')
            smtp.assert_not_called()
            pdf.write_bytes(b'%PDF-changed')
            self.assertRaises(ValueError, run, 'apply')
            pdf.write_bytes(b'%PDF-test')
            run('apply')
            run('apply')
            send = smtp.return_value.__enter__.return_value.send_message
            send.assert_called_once()
            message = send.call_args.args[0]
            self.assertEqual(message['To'], 'agent@muse.ai')
            self.assertIn('Check graduation window', message.get_content())
            self.assertIn('directly through the official employer forms', message.get_content())
            self.assertIn('Stop at the free usage limit', message.get_content())
            run('confirm', '--url', url, '--receipt', 'example-id')
            db = muse.ledger(muse.DATA / 'muse.sqlite')
            self.assertEqual(db.execute('SELECT state,receipt FROM queue').fetchall(), [('confirmed','example-id')])
            db.close()

    def test_targets(self):
        waymo = 'https://careers.withwaymo.com/jobs?gh_jid=123'
        self.assertEqual(muse.target(waymo)[0], muse.target('https://boards.greenhouse.io/waymo/jobs/123')[0])
        self.assertIsNone(muse.target(waymo + '&next=other'))
        self.assertEqual(muse.target('https://boards.greenhouse.io/acme/jobs/123?from=test'),
                         muse.target('https://job-boards.greenhouse.io/acme/jobs/123'))
        for host in ['jobs.lever.co.evil.org', 'bad@jobs.lever.co', 'localhost']:
            self.assertIsNone(muse.target('https://' + host + '/acme/' + 'a'*36))
        job = dict(company='Acme', sources=['intern'], lane='hardware', location_check='US',
                   status='lead_only', url='https://a.wd5.myworkdayjobs.com/en/job/CA/Intern_R123')
        key, url = muse.target(job['url'])
        self.assertEqual(muse.select([job, job], set(), 2), {key: (url, 'robotics')})
        for record in [dict(job, status='stale'), dict(job, location_check='review_location')]:
            self.assertFalse(muse.select([record], set(), 1))
        self.assertFalse(muse.select([job], {key}, 1))

    @patch('muse.smtplib.SMTP_SSL')
    def test_delivery(self, ssl):
        output = patch('builtins.print')
        output.start()
        self.addCleanup(output.stop)
        smtp = ssl.return_value.__enter__.return_value
        db = muse.ledger(':memory:')
        self.addCleanup(db.close)
        args = (db, {'id': ('https://example.org', 'swe')}, 'test', 'test@gmail.com')
        with self.assertRaises(ValueError):
            muse.dispatch(*args, 'agent@muse.ai.invalid', 'test')
        ssl.assert_not_called()
        for lost in (True, False):
            db.execute('DELETE FROM queue')
            db.commit()
            smtp.send_message.reset_mock()
            smtp.send_message.side_effect = TimeoutError if lost else None
            def send():
                muse.dispatch(*args, 'agent@muse.ai', 'test')
            if lost:
                self.assertRaises(TimeoutError, send)
            else:
                send()
            self.assertEqual(db.execute('SELECT state FROM queue').fetchone()[0],
                             'uncertain' if lost else 'sent_to_muse')
            self.assertRaises(sqlite3.IntegrityError, send)
            smtp.send_message.assert_called_once()


if __name__ == '__main__':
    unittest.main()
