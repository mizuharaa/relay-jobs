import sqlite3
import unittest
from unittest.mock import patch
import muse


class Bridge(unittest.TestCase):
    def test_targets(self):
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
        smtp = ssl.return_value.__enter__.return_value
        db = muse.ledger(':memory:')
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
