"""Dated public listings and explicitly fictional LocalLoop demonstration scenarios.

Dates are local WIB. Public listings are not evidence of actual attendance or
registration availability. The CLI labels all timings as simulated unless the
specific start or end is supplied by the cited listing.
"""
from dataclasses import dataclass
from datetime import date, timedelta


ORGANIZERS = (
    ('Ganesha Active Collective', 'sports'),
    ('Ruang Kode Bandung', 'technology'),
    ('Kelas Terbuka Nusantara', 'education'),
    ('Ruang Rupa Sunda', 'arts'),
    ('Jejak Budaya Collective', 'culture'),
    ('Bandung Lestari Circle', 'environment'),
    ('Karier Tumbuh Network', 'career'),
    ('Temu Warga Bandung', 'community'),
)
PARTICIPANTS = (
    'Alya Prameswari', 'Raka Adinata', 'Nadia Putri Lestari', 'Fajar Mahendra',
    'Dinda Amalia', 'Rizky Pratama', 'Salsa Nabila', 'Arif Wicaksono',
    'Keisha Ramadhani', 'Bagas Setiawan', 'Intan Maharani', 'Dimas Saputra',
    'Nisa Azzahra', 'Rafi Nugraha', 'Tania Kusuma', 'Aditya Firmansyah',
    'Maya Anggraini', 'Ilham Hidayat', 'Zahra Safitri', 'Bima Kurniawan',
    'Anindya Larasati', 'Farhan Akbar', 'Citra Puspita', 'Reza Fadillah',
    'Nayla Aulia', 'Gilang Ramadhan', 'Sekar Wulandari', 'Yoga Prasetya',
    'Amira Hanifah', 'Hafiz Maulana', 'Ratih Permata', 'Daffa Syahputra',
    'Melati Suryani', 'Rangga Wiratama', 'Vina Oktaviani', 'Fikri Ananda',
    'Hana Kartika', 'Andra Wijaya', 'Laras Ayuningtyas', 'Iqbal Hakim',
)


@dataclass(frozen=True)
class Listing:
    key: str
    title: str
    first: str
    last: str
    venue: str
    category: str
    organizer: int
    venue_type: str
    description: str
    source: str = ''
    start: str = '09:00'
    end: str = '17:00'
    official_start: bool = False
    official_end: bool = False
    scenario: str = 'normal'
    event_format: str = 'in_person'


# Source URLs checked on 2026-12-09. A past announcement is not necessarily
# proof of occurrence; descriptions distinguish documented dates from outcomes.
PUBLIC = (
    Listing('pocari26', 'Pocari Sweat Run Bandung 2026', '2026-09-19', '2026-09-20', 'Balai Kota Bandung', 'Sports', 0, 'outdoor', 'Two-day road running event with multiple distances.', 'https://jabarprov.go.id/berita/pocari-sweat-run-2026-hari-pertama-ribuan-pelari-ramaikan-bandung-sejak-dini-hari-25809', '05:00', '12:00'),
    Listing('cibadak26', 'Cibadak Fun Day Book III', '2026-09-26', '2026-09-27', 'Jalan Cibadak Lama, Bandung', 'Arts & Culture', 4, 'outdoor', 'Street culture and local creativity festival.', 'https://jagabudaya.jabarprov.go.id/postingan/event-kebudayaan-cibadak-fun-day-book-iii-6aa12231eb9cfd3a28d9d283', '07:00', '23:00', True, True),
    Listing('papandayan26', 'Papandayan Jazz Festival', '2026-10-03', '2026-10-04', 'The Papandayan, Bandung', 'Music', 3, 'mixed', 'Jazz performances and creative music programming.', 'https://hub.ekraf.go.id/agenda-kreatif/detail/papandayan-jazz-festival', '12:00', '22:00'),
    Listing('hackathon26', 'DeepTech for Smart X Hackathon 2026', '2026-10-21', '2026-10-23', 'ITB Ganesha, Bandung (Demo Day)', 'Technology', 1, 'unknown', 'Hackathon with an in-person Demo Day; the listing covers the full programme.', 'https://aisx.itb.ac.id/articles/deeptech-for-smart-x-hackathon-2026'),
    Listing('ascott26', 'Ascott Fun Run Bandung 2026: Road to PajamASRun', '2026-11-01', '2026-11-01', 'Kimaya Braga Bandung by HARRIS', 'Sports', 0, 'outdoor', 'Community run with a pyjama theme.', 'https://mediaindonesia.com/jabar/bisnis/953293/ascott-fun-run-bandung-2026-hadirkan-semangat-olahraga-kebersamaan-dan-kreativitas', '06:00', '10:00'),
    Listing('summarecon26', 'Summarecon Bandung Run Fest 2026', '2026-11-22', '2026-11-22', 'Summarecon Bandung', 'Sports', 0, 'outdoor', 'Road running event; the race website records the 2026 edition.', 'https://summareconbandungmarathon.com/', '05:00', '12:00'),
    Listing('adada26', 'ADADA + CUMULUS 2026', '2026-11-29', '2026-12-01', 'Institut Teknologi Bandung', 'Arts & Culture', 3, 'indoor', 'International conference on digital art, design and emerging technologies.', 'https://itb.ac.id/agenda/info/reimagining-digital-art-and-design-in-the-age-of-ai-creativity-culture-ethics-and-emerging-technologies%3A518'),
    Listing('wirausaha26', 'Gelora Wirausaha ITB 2026: Dari Ruang Kampus Menuju Panggung Pasar', '2026-12-05', '2026-12-05', 'Institut Teknologi Bandung (campus; room not verified)', 'Networking', 6, 'unknown', 'Entrepreneurship seminar and talkshow.', 'https://itb.ac.id/event/info/gelora-wirausaha-itb-2026-dari-ruang-kampus-menuju-panggung-pasar%3A519'),
    Listing('toys26', 'Bandung Toys Art Market 2026', '2026-12-05', '2026-12-06', 'Graha Manggala Siliwangi Bandung', 'Arts & Culture', 3, 'indoor', 'Collectibles, independent craft, toys and hobby communities.', 'https://event.detik.com/1595/bandung-toys-art-market-2026'),
    Listing('prima26', 'PRIMA ITB 2026 x ITB CEO Summit', '2026-12-07', '2026-12-08', 'Aula Barat & Aula Timur ITB', 'Technology', 1, 'indoor', 'Research, innovation and industry collaboration showcase.', 'https://prima.itb.ac.id/prima/2026'),
    Listing('kickfest26', 'KICKFEST REDISCOVER XVII', '2026-12-11', '2026-12-13', 'Laswi Heritage, Bandung', 'Arts & Culture', 3, 'mixed', 'Independent clothing, music and local creative brands.', 'https://ticket.bochihub.com/events/kickfest-2026-mxef53ba', '09:00', '21:00', True, False),
    Listing('hakordia26', 'HAKORDIA BEDAS RUN 2026', '2026-12-12', '2026-12-12', 'Dome Bale Rame, Soreang, Bandung', 'Sports', 0, 'outdoor', 'Community run and walk promoting anti-corruption awareness.', 'https://hakordiabedasrun.bandungkab.go.id/', '06:00', '10:00'),
    Listing('ks26', 'KS Fun Run 2026', '2026-12-12', '2026-12-12', 'Kiara Artha Park, Bandung', 'Sports', 0, 'outdoor', 'Recreational five-kilometre running event.', 'https://bibrunner.com/races/ks-fun-run-2026', '06:00', '10:00'),
    Listing('rencang26', 'RENCANG 2026: Utak Atik Otak', '2026-12-12', '2026-12-12', 'GKI Kebon Jati', 'Community', 7, 'unknown', 'Community gathering listed in the Bandung event calendar.', 'https://adaacara.id/e/rencang-2026-utak-atik-otak-bandung-2026-12-12/', '13:00', '16:30', True, True),
    Listing('soegija26', 'Pemutaran Film Pilihan Karya Garin Nugroho: Soegija', '2026-12-18', '2026-12-18', 'Selasar Sunaryo Art Space', 'Arts & Culture', 3, 'unknown', 'Screening of the film Soegija.', 'https://adaacara.id/e/pemutaran-film-pilihan-karya-garin-nugroho-bandung-2026-12-18/', '18:30', '21:00', True, True),
    Listing('jazz26', 'Jazz Aula Barat #10: Jazz Curiosity "The Sound of Inquiry"', '2026-12-19', '2026-12-19', 'Aula Barat ITB', 'Music', 3, 'indoor', 'Jazz concert at the ITB campus.', 'https://www.itbpress.id/product/tiket-jazz-aula-barat-itb/', '19:00', '22:20', True, False),
    Listing('pine26', 'Pine Run Orchid Forest 2026', '2026-12-20', '2026-12-20', 'Orchid Forest Cikole, Lembang', 'Outdoors', 5, 'outdoor', 'Trail running among the pine forest landscape.', 'https://pinerunorchidforest2026.com/', '06:00', '12:00'),
    Listing('ny26', "NEW YEAR'S EVE CELEBRATION 2027: TROPICAL GLOW", '2026-12-31', '2027-01-01', 'Summarecon Mall Bandung', 'Social', 7, 'mixed', 'New Year celebration listed at the mall.', 'https://adaacara.id/e/new-year-eve-celebration-2027-tropical-bandung-2026-12-31/', '19:00', '01:00'),
    Listing('kokaki27', 'KOKAKI 2027', '2027-01-11', '2027-01-13', 'Amphitheater UPI', 'Arts & Culture', 3, 'unknown', 'Theatre programme at the UPI amphitheater.', 'https://adaacara.id/e/kokaki-2027-bandung-2027-01-11/', '14:00', '20:00', scenario='save'),
    Listing('silent27', 'DO OR SILENT 3rd', '2027-01-16', '2027-01-17', 'Green Room, Bandung', 'Music', 3, 'unknown', 'Anniversary music gathering at Green Room.', 'https://360exp.net/events/baa1857c-2ca1-495c-b608-99222c7b7647', '20:00', '03:00', True, True, scenario='save'),
    Listing('tahura27', 'Tahura Trail Running Race 2027', '2027-01-30', '2027-01-31', 'Taman Hutan Raya Ir. H. Djuanda, Bandung', 'Outdoors', 5, 'outdoor', 'Two-day trail race with several distances and separate starts.', 'https://trailruntahura.com/', '05:30', '17:00', True, scenario='save'),
    Listing('malabar27', 'Malabar Trail Run 2027', '2027-04-18', '2027-04-18', 'Gunung Puntang, Kabupaten Bandung', 'Outdoors', 5, 'outdoor', 'Trail race in southern Bandung.', 'https://malabartrailrun.id/', '06:00', '17:00', scenario='save'),
    Listing('euphoria27', 'Euphoria Life Festival 2027', '2027-04-17', '2027-04-18', 'Bandung (specific venue not verified)', 'Music', 3, 'unknown', 'Music festival announced for Bandung; specific venue not verified.', 'https://snaptix.id/events/euphoria-life-festival-2027', '12:00', '22:00', scenario='save'),
    Listing('vibes27', 'Bandung Vibes Run 2027', '2027-05-02', '2027-05-02', 'Bandung (specific venue not verified)', 'Sports', 0, 'outdoor', 'Music-themed community run; check ticketing for venue updates.', 'https://tiketlari.com/tiket.aspx?ID=1006', '06:00', '10:00', scenario='save'),
    Listing('tony27', 'TONY ANN ASIA TOUR 2027 - BANDUNG', '2027-06-03', '2027-06-03', 'Cornerstone Auditorium - Bandung', 'Music', 3, 'indoor', 'Live piano concert on the Asian tour.', 'https://megatix.co.id/events/tony-ann-bandung-2027?source=presenter', '19:00', '21:00', False, scenario='save'),
    Listing('summarecon27', 'Summarecon Bandung Run Fest 2027', '2027-07-25', '2027-07-25', 'Summarecon Bandung', 'Sports', 0, 'outdoor', 'Future edition of the Bandung road race.', 'https://summareconbandungmarathon.com/', '05:00', '12:00', scenario='save'),
)


def catalog(today: date) -> tuple[Listing, ...]:
    # Fictional events deliberately separate from public listings, date-relative.
    # No provider facility, weather, coordinates or actual registration claims.
    cases = (
        ('coding', 'Intro to Mobile UI Testing', -85, 'Technology', 1, 'indoor', 'normal'),
        ('career', 'Portfolio Review Circle', -65, 'Networking', 6, 'indoor', 'normal'),
        ('garden', 'Urban Garden Skillshare', -43, 'Volunteering', 5, 'outdoor', 'normal'),
        ('culture', 'Sundanese Storytelling Circle', -24, 'Arts & Culture', 4, 'indoor', 'normal'),
        ('study', 'Study Skills Exchange', -15, 'Education', 2, 'indoor', 'normal'),
        ('online', 'Remote Design Critique', -4, 'Workshop', 1, 'unknown', 'normal'),
        ('badminton', 'Badminton Social Doubles', 2, 'Sports', 0, 'indoor', 'full'),
        ('cleanup', 'Neighbourhood Clean-up Walk', 3, 'Volunteering', 5, 'outdoor', 'normal'),
        ('interview', 'Interview Practice Lab', 4, 'Networking', 6, 'indoor', 'closed'),
        ('reading', 'Weekend Reading Circle', 4, 'Education', 2, 'indoor', 'normal'),
        ('food', 'Community Recipe Exchange', 10, 'Food & Drink', 7, 'indoor', 'normal'),
        ('cancel', 'Community Picnic', 12, 'Social', 7, 'outdoor', 'cancelled'),
        ('draftart', 'Printmaking Workshop', 20, 'Arts & Culture', 3, 'indoor', 'draft'),
        ('drafttech', 'Open Source Study Jam', 24, 'Technology', 1, 'indoor', 'draft'),
    )
    descriptions = {
        'coding': 'Practise testing mobile interfaces, spotting usability issues and writing clear bug reports in a guided hands-on session.',
        'career': 'Bring a portfolio or work sample for peer feedback, discussion and ideas for presenting your experience.',
        'garden': 'Exchange practical ideas for growing herbs and vegetables in small urban spaces and caring for shared green areas.',
        'culture': 'Share Sundanese stories, oral traditions and personal memories in a relaxed community circle.',
        'study': 'Explore ways to organise study sessions, share notes and build more sustainable learning routines with peers.',
        'online': 'Join an online peer critique to discuss interface layouts, typography and accessible design choices.',
        'badminton': 'Play friendly doubles matches with rotating partners and enjoy a relaxed session with fellow badminton enthusiasts.',
        'cleanup': 'Meet neighbours for a group walk focused on collecting litter and caring for shared public spaces.',
        'interview': 'Practise introducing yourself, answering common interview questions and giving constructive feedback in pairs.',
        'reading': 'Bring a book, share a favourite passage and exchange reading recommendations in a friendly discussion.',
        'food': 'Exchange favourite home recipes, cooking tips and stories about everyday Indonesian food.',
        'cancel': 'A planned community picnic for conversation, outdoor games and shared snacks. The fictional gathering has been cancelled.',
        'draftart': 'Explore simple printmaking techniques and experiment with patterns in a hands-on creative workshop.',
        'drafttech': 'Work through beginner-friendly open-source contributions, documentation and collaborative Git workflows.',
    }
    extra = []
    for key, title, offset, category, organizer, venue_type, scenario in cases:
        day = (today + timedelta(days=offset)).isoformat()
        online = key == 'online'
        extra.append(Listing(key, title, day, day,
                             '' if online else 'Bandung (venue to be confirmed)',
                             category, organizer, venue_type,
                             descriptions[key],
                             scenario=scenario, event_format='online' if online else 'in_person'))
    return PUBLIC + tuple(extra)


# Two broad options per seeded question retain the existing privacy threshold.
QUESTIONS = {
    'Sports': ('What do you most want from this activity?', ('Improve fitness', 'Enjoy the social experience')),
    'Outdoors': ('What draws you to outdoor activities?', ('Explore nature', 'Challenge myself')),
    'Technology': ('What would you most like to develop?', ('Practical technical skills', 'Collaborative problem solving')),
    'Arts & Culture': ('Which aspect interests you most?', ('Creative expression', 'Culture and community')),
    'Music': ('What draws you to this event?', ('Discover music', 'Enjoy a live performance')),
    'Networking': ('What is your main career goal?', ('Build professional skills', 'Expand my network')),
    'Education': ('What would you like to gain?', ('New study techniques', 'Peer learning')),
    'Workshop': ('What would help you most?', ('Hands-on practice', 'Feedback and discussion')),
    'Volunteering': ('What motivates you to volunteer?', ('Care for the environment', 'Support the community')),
    'Food & Drink': ('What would you like to explore?', ('New recipes', 'Food traditions')),
    'Community': ('What interests you most?', ('Exchange ideas', 'Connect with neighbours')),
    'Social': ('What are you looking forward to?', ('Shared activities', 'Meeting people')),
}
QUESTION_OVERRIDES = {
    'pocari26': ('What kind of running experience interests you?', ('Recreational distance', 'Endurance challenge')),
    'hackathon26': ('Which part of the hackathon interests you?', ('Prototyping', 'Research and pitching')),
    'badminton': ('Which doubles session would you prefer?', ('Casual practice', 'Friendly competition')),
    'toys26': ('What interests you at the market?', ('Collectibles and toys', 'Independent art and craft')),
    'kickfest26': ('What brings you to the festival?', ('Local fashion', 'Music and community')),
    'prima26': ('What would you like to discover?', ('Research projects', 'Industry collaboration')),
}

def interest_question(item: Listing) -> tuple[str, tuple[str, str]]:
    return QUESTION_OVERRIDES.get(item.key, QUESTIONS[item.category])
