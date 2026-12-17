import sqlite3
import tempfile
import json
from contextlib import redirect_stderr, redirect_stdout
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
            job = dict(id='a'*24, company='example', location_check='US', sources=['intern'], status='lead_only', lane='swe', url=url)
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
            run('preview', '--job', job['id'])
            with redirect_stderr(StringIO()):
                self.assertRaises(SystemExit, run, 'apply', '--job', 'b'*24)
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

    @patch('muse.smtplib.SMTP_SSL')
    def test_brief_is_preview_only_until_matching_hash_and_never_queues_jobs(self, smtp):
        with tempfile.TemporaryDirectory() as directory, patch.object(muse, 'DATA', muse.Path(directory)), \
                patch.dict(muse.os.environ, MUSE_TO='agent@muse.ai', MUSE_GMAIL='test@gmail.com',
                           MUSE_APP_PASSWORD='test'), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            path = muse.DATA / 'night.json'
            data = dict(mode='morning', data={'repos': []}, brief='private owner notes')
            path.write_text(json.dumps(data))
            args = ['muse.py', 'brief', '--nightshift', str(path)]

            def run(*options):
                with patch.object(muse.sys, 'argv', [*args, *options]):
                    muse.main()

            run()
            self.assertNotIn('private owner notes', out.getvalue())
            old = out.getvalue().split()[-1]
            url = 'https://job-boards.greenhouse.io/example/jobs/123'
            job = dict(id='b'*24, company='demo', location_check='US', sources=[], status='lead_only', lane='swe', url=url)
            (muse.DATA / 'jobs.json').write_text(json.dumps([job]))
            (muse.DATA / 'status.json').write_text(json.dumps(dict(checked_at=muse.datetime.now(muse.timezone.utc).isoformat())))
            self.assertRaises(SystemExit, run, '--count', '1', '--send-brief', old)
            run('--count', '1')
            smtp.assert_not_called()
            run('--count', '1', '--send-brief', out.getvalue().split()[-1])
            send = smtp.return_value.__enter__.return_value.send_message
            send.assert_called_once()
            message = send.call_args.args[0]
            self.assertIn('Advice only', message['Subject'])
            self.assertIn(url, message.get_content())
            self.assertIn('nightshift', message.get_content())
            db = muse.ledger(muse.DATA / 'muse.sqlite')
            self.assertEqual(db.execute('SELECT count(*) FROM queue').fetchone()[0], 0)
            db.close()

    def test_review_history_is_local_and_bound_to_the_source(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(muse, 'DATA', muse.Path(directory)):
            job = 'a' * 24
            pdf = muse.DATA / 'base.pdf'
            pdf.write_bytes(b'%PDF-old')
            info = dict(path=str(pdf), confirmed_by_user=True, sha256=muse.hashlib.sha256(pdf.read_bytes()).hexdigest())
            profile = muse.DATA / 'profile.json'
            profile.write_text(json.dumps(dict(resumes={'swe': info})))
            (muse.DATA / 'jobs.json').write_text(json.dumps([dict(id=job, status='lead_only', company='Demo', title='Developer')]))
            path = muse.DATA / 'review.json'
            db = muse.ledger(':memory:')
            self.addCleanup(db.close)
            record = dict(job_id=job, variant='swe', pdf_sha256=info['sha256'],
                          approved_at='2026-12-15T02:00:00.000Z', text='Résumé\nC++')
            def export():
                payload = json.dumps(list(record.values()), separators=(',', ':'), ensure_ascii=False)
                path.write_text(json.dumps(dict(record, checksum=muse.hashlib.sha256(payload.encode()).hexdigest())))
            export()
            with redirect_stdout(StringIO()) as output:
                muse.save_review(db, path)
                muse.save_review(db, path)
                lead = dict(id=job, company='Demo', lane='hardware', location_check='US', sources=[],
                            url='https://job-boards.greenhouse.io/demo/jobs/101', status='lead_only')
                selected, = muse.select([lead], set(), 1, db).values()
                self.assertEqual(selected[1], 'swe')
                self.assertEqual(db.execute('SELECT count(*) FROM reviews').fetchone()[0], 1)
                path.write_text(path.read_text().replace('C++', 'Rust'))
                self.assertRaisesRegex(ValueError, 'Review changed', muse.save_review, db, path)
                record['job_id'] = job[:-1] + 'b'
                export()
                self.assertRaisesRegex(ValueError, 'Job ID', muse.save_review, db, path)
                record.update(job_id=job, text='Résumé updated')
                export()
                muse.save_review(db, path)
                pdf.write_bytes(b'%PDF-new')
                info['sha256'] = muse.hashlib.sha256(pdf.read_bytes()).hexdigest()
                profile.write_text(json.dumps(dict(resumes={'swe': info})))
                self.assertRaisesRegex(ValueError, 'Base PDF changed', muse.save_review, db, path)
                self.assertRaisesRegex(ValueError, 'Base PDF changed', muse.select, [lead], set(), 1, db)
                muse.history(db, job)
                self.assertEqual(output.getvalue().count('PDF changed or unavailable'), 2)
                self.assertIn('Résumé updated', output.getvalue())
                self.assertIn('Demo · Developer', output.getvalue())
                self.assertEqual(db.execute('SELECT count(*) FROM queue').fetchone()[0], 0)

    def test_muse_reports_block_duplicates_and_never_confirm(self):
        db = muse.ledger(':memory:')
        self.addCleanup(db.close)
        url = 'https://boards.greenhouse.io/demo/jobs/42'
        key, canonical = muse.target(url)
        row = dict(url=url, status='blocked', note='Sign-in required')
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            path = muse.Path(directory) / 'report.json'

            def report(*rows):
                path.write_text(json.dumps(dict(results=rows)))
                muse.reconcile(db, path)

            self.assertRaises(ValueError, report, row, dict(row, url=canonical))
            self.assertRaises(ValueError, report, row, dict(row, url='https://invalid.example/'))
            self.assertEqual(db.execute('SELECT count(*) FROM queue').fetchone()[0], 0)
            report(row)
            report(dict(row, status='submitted', note='Ref 123'))
            report(row)
            self.assertEqual(db.execute('SELECT id,state,muse_note,receipt FROM queue').fetchall(),
                             [(key, 'reported_submitted', 'Ref 123', None)])
            job = dict(company='Demo', lane='swe', status='lead_only', location_check='US', sources=[], url=canonical)
            self.assertFalse(muse.select([job], {r[0] for r in db.execute('SELECT id FROM queue')}, 1))
            db.execute("UPDATE queue SET state='confirmed',receipt='123'")
            report(row)
            self.assertEqual(db.execute('SELECT state FROM queue').fetchone()[0], 'confirmed')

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
