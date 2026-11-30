"""Small corpora in English and in Japanese: shared by the tests of the corpus."""

from __future__ import annotations

from limonium.corpus import Document

ENGLISH = [
    Document("https://acme.example/about", "Acme Robotics was founded by Hana Mori in 1999."),
    Document("https://people.example/mori", "Hana Mori was born in Nagoya in 1960. Hana Mori studied in Kyoto."),
    Document("https://places.example/kyoto", "Kyoto was the capital of Japan for more than a thousand years."),
]
JAPANESE = [
    Document("https://ja.example/nagoya", "名古屋市は愛知県の県庁所在地である。名古屋城で知られる。"),
    Document("https://ja.example/kyoto", "京都市は京都府の府庁所在地である。"),
    Document("https://ja.example/mori", "森花は1960年に名古屋で生まれた。"),
]
