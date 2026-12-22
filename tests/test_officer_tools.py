"""Officer tools: monthly theme, impact numbers, photos and slideshows saved in the database."""
from io import BytesIO
from uuid import uuid4

import pytest

from app import GalleryImage, ImpactStatistic, Presentation, SiteContent, StoredFile, User, app, db


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()


@pytest.fixture
def officer(client):
    email = f'officer-{uuid4().hex[:8]}@test.com'
    with app.app_context():
        user = User(first_name='Main', last_name='Officer', email=email, requested_role='officer',
                    role='officer', approved=True)
        user.set_password('StrongPass1!')
        db.session.add(user)
        db.session.commit()
        user_id = user.id
    client.get('/logout')
    client.post('/login', data={'email': email, 'password': 'StrongPass1!'})
    yield user_id
    client.get('/logout')
    with app.app_context():
        db.session.delete(db.session.get(User, user_id))
        db.session.commit()


def editor_form(theme):
    form = {'monthly_theme': theme}
    for key in ['about', 'divisions', 'workshops', 'partnerships']:
        form[f'{key}_title'] = key.title()
        form[f'{key}_content'] = f'{key} text'
    return form


def test_monthly_theme_shows_on_explore_and_feed(client, officer):
    theme = f'Space Explorers {uuid4().hex[:4]}'
    response = client.post('/admin/monthly-theme', data={'monthly_theme': theme})
    assert response.headers['Location'].endswith('/divisions')  # lands on Explore
    assert theme.encode() in client.get('/divisions').data
    feed = client.get('/api/site-info')
    assert feed.get_json()['monthlyTheme'] == theme
    assert feed.headers['Access-Control-Allow-Origin'] == 'https://themeltsprogram.com'
    for origin in ['https://themeltsprogram.com', 'https://thanmayakanoop2010.github.io']:
        assert client.get('/api/site-info', headers={'Origin': origin}).headers['Access-Control-Allow-Origin'] == origin
    assert client.get('/api/site-info', headers={'Origin': 'https://evil.example'}).headers['Access-Control-Allow-Origin'] != 'https://evil.example'


def test_impact_numbers_can_be_edited_and_deleted(client, officer):
    label = f'Kids reached {uuid4().hex[:4]}'
    client.post('/admin/content', data={'category': 'impact', 'title': label, 'description': '10', 'department': 'Medicine'})
    with app.app_context():
        stat_id = ImpactStatistic.query.filter_by(label=label).first().id
    client.post(f'/admin/impact/{stat_id}/edit', data={'label': label, 'value': '250', 'display_order': '1'})
    assert b'250' in client.get('/impact').data
    client.post(f'/admin/content/impact/{stat_id}/delete')
    with app.app_context():
        assert db.session.get(ImpactStatistic, stat_id) is None


def test_photos_are_kept_in_the_database_and_removed_with_their_item(client, officer):
    title = f'Science fair {uuid4().hex[:4]}'
    client.post('/admin/content', data={
        'category': 'gallery', 'department': 'Science', 'title': title, 'published': 'on',
        'image': (BytesIO(b'\x89PNG fake'), 'fair.png'),
    }, content_type='multipart/form-data')
    with app.app_context():
        photo = GalleryImage.query.filter_by(title=title).first()
        assert photo.image_url.startswith('/files/')
        photo_id, url = photo.id, photo.image_url
    served = client.get(url)
    assert served.status_code == 200 and served.mimetype == 'image/png'
    assert served.headers['X-Content-Type-Options'] == 'nosniff'
    feed = client.get('/api/site-info').get_json()
    assert any(p['title'] == title for p in feed['divisions']['science']['photos'])
    client.post(f'/admin/content/gallery/{photo_id}/delete')
    assert client.get(url).status_code == 404


def test_slideshow_link_is_saved(client, officer):
    title = f'Robots 101 {uuid4().hex[:4]}'
    client.post('/admin/content', data={
        'category': 'presentation', 'department': 'Engineering', 'title': title, 'description': 'Intro',
        'link_url': 'https://docs.google.com/presentation/d/abc/edit', 'published': 'on',
    })
    with app.app_context():
        item = Presentation.query.filter_by(title=title).first()
        assert item.file_url == 'https://docs.google.com/presentation/d/abc/edit'
        item_id = item.id
    client.post(f'/admin/content/presentation/{item_id}/delete')

    bad = f'Bad link {uuid4().hex[:4]}'
    client.post('/admin/content', data={'category': 'presentation', 'department': 'Engineering', 'title': bad,
                                        'link_url': 'javascript:alert(1)'})
    with app.app_context():
        assert Presentation.query.filter_by(title=bad).first() is None


def test_web_pages_cannot_be_uploaded_as_photos(client, officer):
    before = None
    with app.app_context():
        before = StoredFile.query.count()
    client.post('/team/manage', data={
        'name': 'Test', 'position': 'VP', 'bio': 'Hi',
        'image': (BytesIO(b'<script>alert(1)</script>'), 'evil.html'),
    }, content_type='multipart/form-data')
    with app.app_context():
        assert StoredFile.query.count() == before


def test_team_page_layout_president_vps_and_departments(client, officer):
    from app import TeamMember
    tag = uuid4().hex[:6]
    client.post('/team/manage', data={'name': f'Pres {tag}', 'position': 'President', 'bio': 'I lead MELTS.',
                                      'team_group': 'president'})
    client.post('/team/manage', data={'name': f'VP {tag}', 'position': 'VP of Outreach', 'bio': 'Hello!',
                                      'team_group': 'vp'})
    client.post('/team/manage', data={'name': f'Medic {tag}', 'position': 'Member', 'bio': 'I love biology.',
                                      'team_group': 'member', 'department': 'Medicine'})
    client.get('/team')  # shows the last 'Saved' message
    page = client.get('/team').data.decode()
    assert page.index(f'Pres {tag}') < page.index(f'VP {tag}') < page.index('Meet our departments')
    assert f'Medic {tag}' not in page
    assert f'Medic {tag}' in client.get('/team/medicine').data.decode()

    with app.app_context():
        medic = TeamMember.query.filter_by(name=f'Medic {tag}').first()
        medic_id = medic.id
    client.post(f'/team/{medic_id}/edit', data={
        'name': f'Medic {tag}', 'position': 'Member', 'bio': 'New statement', 'team_group': 'member',
        'department': 'Medicine', 'image': (BytesIO(b'\x89PNG pic'), 'me.png'),
    }, content_type='multipart/form-data')
    with app.app_context():
        medic = db.session.get(TeamMember, medic_id)
        assert medic.bio == 'New statement' and medic.image_url.startswith('/files/')

    feed = client.get('/api/site-info').get_json()['team']
    assert any(p['name'] == f'Pres {tag}' for p in feed['presidents'])
    assert any(p['name'] == f'Medic {tag}' for p in feed['departments']['medicine'])

    # a department member needs a department
    client.post('/team/manage', data={'name': f'Lost {tag}', 'position': 'Member', 'team_group': 'member'})
    with app.app_context():
        assert TeamMember.query.filter_by(name=f'Lost {tag}').first() is None
        for member in TeamMember.query.filter(TeamMember.name.like(f'%{tag}')).all():
            client.post(f'/team/{member.id}/delete')
