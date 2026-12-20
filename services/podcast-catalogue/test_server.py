"""services/podcast-catalogue/server.py without the network: lengths, prices, feeds and the address rule."""
import socket
import time
import unittest

import server

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel><title>A Show</title>
<item><title>One</title><pubDate>Mon, 02 Nov 2026 10:00:00 +0000</pubDate><itunes:duration>1:02:03</itunes:duration></item>
<item><title>Two</title><pubDate>Tue, 10 Nov 2026 10:00:00 +0000</pubDate><itunes:duration>45:00</itunes:duration></item>
<item><title>Three</title><pubDate>Wed, 18 Nov 2026 10:00:00 +0000</pubDate><itunes:duration>301</itunes:duration></item>
<item><title>Four</title><pubDate>not a date</pubDate></item>
</channel></rss>"""


def resolver(address):
    return lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]


class Lengths(unittest.TestCase):
    def test_the_forms_feeds_use(self):
        self.assertEqual(server.duration_seconds("1:02:03"), 3723)
        self.assertEqual(server.duration_seconds("45:00"), 2700)
        self.assertEqual(server.duration_seconds("301"), 301)
        self.assertEqual(server.duration_seconds("12.4"), 13)

    def test_what_is_not_a_length(self):
        for text in (None, "", "abc", "1:2:3:4", "-5", "0", "90000", "nan", "1:-2"):
            self.assertIsNone(server.duration_seconds(text), text)


class Prices(unittest.TestCase):
    def test_x402_rounds_each_file_up_to_five_minutes_and_the_card_plan_counts_minutes(self):
        p = server.prices([3723, 2700, 301])
        self.assertEqual(p["seconds"], 6724)
        self.assertEqual(p["x402_usd"], 0.13 + 0.09 + 0.02)   # 13, 9 and 2 started five-minute blocks
        self.assertEqual(p["card_usd"], 0.23)                  # 112.07 minutes × $0.002, rounded up to a cent
        self.assertEqual(p["longest_minutes"], 63)

    def test_no_lengths(self):
        self.assertEqual(server.prices([])["x402_usd"], 0)


class Feeds(unittest.TestCase):
    def test_a_feed_with_a_missing_length(self):
        f = server.read_feed(FEED)
        self.assertEqual(f["lengths"], [3723, 2700, 301])
        self.assertEqual(f["missing"], 1)
        self.assertEqual(f["dates"], ["2026-11-02", "2026-11-10", "2026-11-18"])
        self.assertEqual(f["title"], "A Show")

    def test_not_rss_and_empty(self):
        with self.assertRaises(server.Refused):
            server.read_feed(b"<html><body>no</body>")
        with self.assertRaises(server.Refused):
            server.read_feed(b"<rss><channel><title>x</title></channel></rss>")

    def test_recent_public_enclosures_with_valid_durations(self):
        items = []
        for day in range(1, 8):
            items.append(f'<item><title>Episode {day}</title><pubDate>0{day} Dec 2026 10:00:00 +0000</pubDate>'
                         f'<itunes:duration>10:01</itunes:duration><enclosure url="https://media.example/{day}.mp3"/></item>')
        items.append('<item><title>Private</title><itunes:duration>40</itunes:duration>'
                     '<enclosure url="http://127.0.0.1/private"/></item>')
        items.append('<item><title>Too short</title><itunes:duration>5</itunes:duration>'
                     '<enclosure url="https://media.example/tiny.mp3"/></item>')
        rss = '<rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel><title>A Show</title>' + ''.join(items) + '</channel></rss>'
        f = server.read_feed(rss.encode())
        self.assertEqual(len(f["lengths"]), 9)
        self.assertEqual([e["title"] for e in f["recent"]], [f"Episode {day}" for day in range(7, 2, -1)])
        self.assertEqual(f["recent"][0]["seconds"], 601)
        self.assertFalse(server.media_url("https://user:pass@example.org/mp3"))
        self.assertFalse(server.media_url("https://localhost/a"))


class Addresses(unittest.TestCase):
    def test_only_public_addresses(self):
        self.assertEqual(server.public_address("feeds.example", 443, resolver("93.184.216.34")), "93.184.216.34")
        for private in ("127.0.0.1", "10.0.0.5", "192.168.1.2", "169.254.169.254", "::1", "fc00::1", "100.64.0.1"):
            with self.assertRaises(server.Refused, msg=private):
                server.public_address("feeds.example", 443, resolver(private))

    def test_fetch_refuses_before_connecting(self):
        deadline = time.monotonic() + 5
        for url in ("file:///etc/passwd", "ftp://example.org/x", "https://user:pw@example.org/", "https:///x"):
            with self.assertRaises(server.Refused, msg=url):
                server.fetch(url, 1000, deadline, resolver("93.184.216.34"))
        with self.assertRaises(server.Refused):
            server.fetch("https://internal.example/feed", 1000, deadline, resolver("10.1.2.3"))

    def test_a_show_is_chosen_by_its_directory_number_only(self):
        for bad in ("", "abc", "https://example.org/feed.xml", "1" * 13, "12;34"):
            with self.assertRaises(server.Refused, msg=bad):
                server.show(bad)

    def test_search_needs_two_characters(self):
        with self.assertRaises(server.Refused):
            server.search(" a ")


if __name__ == "__main__":
    unittest.main()
