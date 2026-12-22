"""Search engine setup: public pages point to themeltsprogram.com, private pages stay out."""
import json
import re
import xml.dom.minidom
from pathlib import Path

from app import app

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ['index.html', 'about.html', 'explore.html', 'team.html', 'impact.html', 'workshops.html', 'quiz.html', 'contact.html']


def test_public_static_pages_have_unique_titles_descriptions_and_canonicals():
    titles, descriptions = set(), set()
    for name in PUBLIC:
        html = (ROOT / name).read_text(encoding='utf-8')
        title = re.search(r'<title>([^<]+)</title>', html).group(1)
        description = re.search(r'<meta name="description" content="([^"]+)">', html).group(1)
        canonical = re.search(r'<link rel="canonical" href="([^"]+)">', html).group(1)
        assert canonical == 'https://themeltsprogram.com/' + ('' if name == 'index.html' else name)
        assert 'og:title' in html and 'og:image' in html and 'noindex' not in html
        titles.add(title)
        descriptions.add(description)
    assert len(titles) == len(PUBLIC) and len(descriptions) == len(PUBLIC)


def test_homepage_describes_melts_as_an_educational_organization():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.+?)</script>', html)]
    assert any(b['@type'] == 'EducationalOrganization' and b['url'] == 'https://themeltsprogram.com/' for b in blocks)


def test_personal_pages_are_noindex():
    for name in ['my-list.html', 'account.html']:
        assert 'name="robots" content="noindex' in (ROOT / name).read_text(encoding='utf-8')


def test_sitemap_only_lists_real_public_pages():
    doc = xml.dom.minidom.parse(str(ROOT / 'sitemap.xml'))
    locs = [node.firstChild.data for node in doc.getElementsByTagName('loc')]
    assert len(locs) == len(set(locs))
    for loc in locs:
        assert loc.startswith('https://themeltsprogram.com/')
        path = loc.removeprefix('https://themeltsprogram.com/').split('?')[0] or 'index.html'
        assert (ROOT / path).exists(), loc
        assert path not in {'my-list.html', 'account.html'}
    robots = (ROOT / 'robots.txt').read_text(encoding='utf-8')
    assert 'Sitemap: https://themeltsprogram.com/sitemap.xml' in robots


def test_every_image_has_alt_text():
    for name in PUBLIC + ['division.html', 'my-list.html', 'account.html']:
        html = (ROOT / name).read_text(encoding='utf-8')
        for tag in re.findall(r'<img\b[^>]*>', html):
            assert 'alt=' in tag, (name, tag)


def test_render_pages_point_to_public_site_and_hide_private_ones():
    app.config['TESTING'] = True
    client = app.test_client()
    page = client.get('/about').get_data(as_text=True)
    assert '<link rel="canonical" href="https://themeltsprogram.com/about.html">' in page and 'noindex' not in page
    assert 'href="https://themeltsprogram.com/division.html?slug=science"' in client.get('/division/science').get_data(as_text=True)
    for path in ['/login', '/register']:
        assert 'name="robots" content="noindex' in client.get(path).get_data(as_text=True)
    robots = client.get('/robots.txt').get_data(as_text=True)
    assert 'Disallow: /admin' in robots and 'Disallow: /chat' in robots
