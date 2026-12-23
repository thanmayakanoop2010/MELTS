"""Team chat access, executive photo access and the contact form."""
from io import BytesIO
from uuid import uuid4

import pytest

from app import ChatMessage, ContactMessage, DirectMessage, GalleryImage, StoredFile, User, app, db


@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['CHAT_ENABLED'] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()
    app.config['CHAT_ENABLED'] = False


@pytest.fixture
def people(client):
    """An officer, an executive, an outreach member, a Medicine member, a Law member and a student."""
    specs = {
        'officer': ('officer', ''),
        'exec': ('executive_member', ''),
        'outreach': ('outreach_member', ''),
        'member': ('department_member', 'Medicine'),
        'law': ('department_member', 'Law'),
        'student': ('student', ''),
    }
    ids = {}
    with app.app_context():
        for key, (role, department) in specs.items():
            user = User(first_name=key.title(), last_name='Test', email=f'{key}-{uuid4().hex[:8]}@test.com',
                        requested_role=role, role=role, department=department, approved=True,
                        profile_image_url='/files/0/face.png')
            user.set_password('StrongPass1!')
            db.session.add(user)
            db.session.flush()
            ids[key] = (user.id, user.email)
        db.session.commit()
    yield ids
    client.get('/logout')
    with app.app_context():
        user_ids = [user_id for user_id, _ in ids.values()]
        ChatMessage.query.filter(ChatMessage.sender_id.in_(user_ids)).delete()
        DirectMessage.query.filter(DirectMessage.sender_id.in_(user_ids)).delete()
        for user_id in user_ids:
            db.session.delete(db.session.get(User, user_id))
        db.session.commit()


def heic_photo():
    """A real iPhone-style HEIC picture."""
    from PIL import Image
    import pillow_heif
    pillow_heif.register_heif_opener()
    out = BytesIO()
    Image.new('RGB', (1200, 900), (200, 120, 90)).save(out, 'HEIF')
    out.seek(0)
    return out


def log_in(client, people, key):
    client.get('/logout')
    client.post('/login', data={'email': people[key][1], 'password': 'StrongPass1!'})


def test_students_cannot_open_chat(client, people):
    log_in(client, people, 'student')
    assert client.get('/chat').status_code == 403
    assert client.post('/chat/room/everyone/messages', json={'message': 'hi'}).status_code == 403
    assert b'My List' in client.get('/my-list').data


def test_rooms_follow_roles(client, people):
    log_in(client, people, 'member')
    page = client.get('/chat').data
    assert b'MELTS Team' in page and b'"medicine"' in page
    assert b'"leadership"' not in page and b'"law"' not in page and b'"outreach"' not in page
    assert b'Medicine Department' in page  # name and role only
    assert client.post('/chat/room/everyone/messages', json={'message': 'Hello team!'}).status_code == 201
    assert client.post('/chat/room/medicine/messages', json={'message': 'Hi Medicine'}).status_code == 201
    assert client.get('/chat/room/leadership/messages').status_code == 404
    assert client.get('/chat/room/law/messages').status_code == 404

    log_in(client, people, 'outreach')
    page = client.get('/chat').data
    assert b'"outreach"' in page and b'"leadership"' not in page and b'"medicine"' not in page

    log_in(client, people, 'exec')
    messages = client.get('/chat/room/everyone/messages').get_json()['messages']
    assert any(m['message'] == 'Hello team!' for m in messages)
    assert client.post('/chat/room/leadership/messages', json={'message': 'Leaders only'}).status_code == 201
    page = client.get('/chat').data
    assert b'"leadership"' in page
    for room in [b'"outreach"', b'"medicine"', b'"law"', b'"science"']:
        assert room not in page  # executives only see the groups they're in
    assert client.get('/chat/room/medicine/messages').status_code == 404

    log_in(client, people, 'officer')
    page = client.get('/chat').data
    for room in [b'"leadership"', b'"outreach"', b'"medicine"', b'"law"', b'"science"']:
        assert room in page


def test_chat_needs_a_face_photo(client, people):
    with app.app_context():
        db.session.get(User, people['outreach'][0]).profile_image_url = ''
        db.session.commit()
    log_in(client, people, 'outreach')
    assert client.get('/chat').headers['Location'].endswith('/profile')
    response = client.post('/profile', data={'first_name': 'Out', 'last_name': 'Reach'})
    with app.app_context():
        assert db.session.get(User, people['outreach'][0]).first_name == 'Outreach'  # not saved without a photo
    response = client.post('/profile', data={
        'first_name': 'Out', 'last_name': 'Reach', 'then': 'chat',
        'profile_image': (heic_photo(), 'IMG_0001.HEIC'),
    }, content_type='multipart/form-data')
    assert response.headers['Location'].endswith('/chat')
    assert client.get('/chat').status_code == 200
    with app.app_context():
        user = db.session.get(User, people['outreach'][0])
        assert user.first_name == 'Out' and user.profile_image_url.startswith('/files/')
        url = user.profile_image_url
        db.session.delete(db.session.get(StoredFile, int(url.split('/')[2])))
        db.session.commit()


def test_direct_messages_between_team_members_only(client, people):
    log_in(client, people, 'member')
    law_id = people['law'][0]
    assert client.post(f'/chat/{law_id}/messages', json={'message': 'Hey!'}).status_code == 201
    assert client.get(f'/chat/{people["student"][0]}/messages').status_code == 404
    log_in(client, people, 'law')
    messages = client.get(f'/chat/{people["member"][0]}/messages').get_json()['messages']
    assert [m['message'] for m in messages] == ['Hey!']


def test_executive_uploads_for_every_department(client, people):
    log_in(client, people, 'exec')
    assert client.get('/dashboard').headers['Location'].endswith('/admin/content')
    page = client.get('/admin/content').data
    assert b'Video' in page and b'Impact number' not in page and b'Save numbers' not in page
    caption = f'Exec photo {uuid4().hex[:6]}'
    response = client.post('/admin/content', data={
        'category': 'gallery', 'department': 'Law', 'title': caption, 'published': 'on',
        'image': (BytesIO(b'\x89PNG\r\n\x1a\nfake'), 'pic.png'),
    }, content_type='multipart/form-data')
    assert response.headers['Location'].endswith('/division/law#photos')
    video_title = f'Robot video {uuid4().hex[:6]}'
    client.post('/admin/content', data={
        'category': 'video', 'department': 'Engineering', 'title': video_title, 'published': 'on',
        'video_link': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
    })
    with app.app_context():
        photo = GalleryImage.query.filter_by(title=caption).first()
        video = GalleryImage.query.filter_by(title=video_title).first()
        assert photo.department == 'Law'
        assert (video.media_kind, video.video_url) == ('embed', 'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ')
        photo_id, video_id = photo.id, video.id
    assert b'youtube-nocookie.com/embed/dQw4w9WgXcQ' in client.get('/division/engineering').data
    # Executives can't touch impact numbers or the officer-only numbers.
    assert client.post('/admin/content', data={'category': 'impact', 'title': 'x', 'description': '1'}).status_code == 403
    assert client.post('/admin/site-numbers', data={'workshop_count': '99'}).status_code == 403
    assert client.get('/admin/monthly-theme').status_code == 403
    client.post(f'/admin/content/gallery/{photo_id}/delete')
    client.post(f'/admin/content/gallery/{video_id}/delete')
    with app.app_context():
        assert db.session.get(GalleryImage, photo_id) is None and db.session.get(GalleryImage, video_id) is None

    for key in ['member', 'outreach']:
        log_in(client, people, key)
        assert client.get('/admin/content').status_code == 403
        assert client.get('/dashboard').headers['Location'].endswith('/chat')


def test_bad_video_links_are_refused(client, people):
    log_in(client, people, 'exec')
    title = f'Bad video {uuid4().hex[:6]}'
    client.post('/admin/content', data={'category': 'video', 'department': 'Law', 'title': title,
                                        'video_link': 'javascript:alert(1)'})
    client.post('/admin/content', data={'category': 'video', 'department': 'Law', 'title': title,
                                        'video_link': 'https://evil.example/watch?v=abcdefg'})
    with app.app_context():
        assert GalleryImage.query.filter_by(title=title).count() == 0


def test_officer_sets_workshop_and_student_numbers(client, people):
    log_in(client, people, 'officer')
    response = client.post('/admin/site-numbers', data={'workshop_count': '12', 'students_impacted': '340'})
    assert response.headers['Location'].endswith('/impact')
    page = client.get('/impact').data
    assert b'>12<' in page and b'>340<' in page
    feed = client.get('/api/site-info').get_json()
    assert (feed['workshopCount'], feed['participantsReached']) == ('12', '340')
    client.post('/admin/site-numbers', data={'workshop_count': '', 'students_impacted': ''})
    assert client.get('/api/site-info').get_json()['workshopCount'] != '12'


def test_officer_approvals_tab(client, people):
    email = f'newexec-{uuid4().hex[:8]}@team.com'
    client.get('/logout')
    client.post('/register', data={'first_name': 'Nia', 'last_name': 'New', 'email': email,
                                   'password': 'StrongPass1!', 'requested_role': 'executive_member'})
    log_in(client, people, 'officer')
    home = client.get('/').data
    assert b'Approvals' in home and b'approval-badge' in home
    page = client.get('/admin/approvals').data
    assert b'Nia New' in page
    with app.app_context():
        user_id = User.query.filter_by(email=email).first().id
    response = client.post('/admin/approvals', data={'user_id': user_id, 'role': 'executive_member', 'approve': 'approve'})
    assert response.headers['Location'].endswith('/admin/approvals')
    with app.app_context():
        user = db.session.get(User, user_id)
        assert (user.role, user.requested_role) == ('executive_member', 'executive_member')
        db.session.delete(user)
        db.session.commit()
    log_in(client, people, 'student')
    assert b'Approvals' not in client.get('/').data
    assert client.get('/admin/approvals').status_code == 403


def test_team_members_cannot_change_their_own_department(client, people):
    log_in(client, people, 'member')
    client.post('/profile', data={'first_name': 'Member', 'last_name': 'Test', 'department': 'Law'})
    with app.app_context():
        assert db.session.get(User, people['member'][0]).department == 'Medicine'


def test_contact_form_saves_message_for_officer(client, people):
    client.get('/logout')
    note = f'Can MELTS visit our school? {uuid4().hex[:6]}'
    response = client.post('/contact', data={'name': 'Ms. Rivera', 'email': 'teacher@school.org', 'message': note})
    assert '/contact?sent=1' in response.headers['Location']
    response = client.post('/contact', data={
        'name': 'Ms. Rivera', 'email': 'teacher@school.org', 'message': 'from pages',
        'return_to': 'https://thanmayakanoop2010.github.io/MELTS/about.html',
    })
    assert response.headers['Location'] == 'https://thanmayakanoop2010.github.io/MELTS/about.html?sent=1#contact-form'
    response = client.post('/contact', data={'name': 'X', 'email': 'x@y.com', 'message': 'hi', 'return_to': 'https://evil.example/'})
    assert response.headers['Location'].startswith('/contact')
    # Robots that fill the hidden field are ignored.
    client.post('/contact', data={'name': 'Bot', 'email': 'bot@spam.com', 'message': 'buy', 'website': 'spam'})
    with app.app_context():
        assert ContactMessage.query.filter_by(message=note).count() == 1
        assert ContactMessage.query.filter_by(email='bot@spam.com').count() == 0
    log_in(client, people, 'officer')
    assert note.encode() in client.get('/admin/messages').data
    log_in(client, people, 'exec')
    assert client.get('/admin/messages').status_code == 403
    with app.app_context():
        ContactMessage.query.filter(ContactMessage.email.in_(['teacher@school.org', 'x@y.com'])).delete()
        db.session.commit()


def test_impact_cards_count_workshops_automatically(client, people):
    from datetime import date
    from app import ImpactStatistic, Workshop
    with app.app_context():
        for label in ['Workshops conducted', 'Students reached']:
            if not ImpactStatistic.query.filter_by(label=label).first():
                db.session.add(ImpactStatistic(label=label, value='Growing'))
        workshop = Workshop(title='Test lab', description='x', date=date(2026, 1, 5),
                            participants_reached=25, created_by=people['officer'][0])
        db.session.add(workshop)
        db.session.commit()
        workshop_id = workshop.id
    cards = {c['label']: c['value'] for c in client.get('/api/site-info').get_json()['impact']}
    with app.app_context():
        expected_workshops = Workshop.query.count()
    assert cards['Workshops conducted'] == str(expected_workshops)
    assert int(cards['Students reached']) >= 25
    page = client.get('/impact').data
    assert b'impact-secondary' not in page
    with app.app_context():
        db.session.delete(db.session.get(Workshop, workshop_id))
        db.session.commit()


def test_profile_photo_accepts_any_picture_but_not_other_files(client, people):
    from PIL import Image
    log_in(client, people, 'student')
    for name, fmt in [('pic.bmp', 'BMP'), ('pic.tiff', 'TIFF'), ('pic.webp', 'WEBP'), ('pic.png', 'PNG')]:
        data = BytesIO()
        Image.new('RGBA' if fmt == 'PNG' else 'RGB', (900, 600), (30, 90, 200)).save(data, fmt)
        data.seek(0)
        client.post('/profile', data={'first_name': 'Student', 'last_name': 'Test', 'profile_image': (data, name)},
                    content_type='multipart/form-data')
        with app.app_context():
            url = db.session.get(User, people['student'][0]).profile_image_url
            stored = db.session.get(StoredFile, int(url.split('/')[2]))
            assert stored.content_type == 'image/jpeg'
            assert max(Image.open(BytesIO(stored.data)).size) == 512
    client.post('/profile', data={'first_name': 'Student', 'last_name': 'Test',
                                  'profile_image': (BytesIO(b'%PDF-1.4 not a picture'), 'homework.pdf')},
                content_type='multipart/form-data')
    with app.app_context():
        user = db.session.get(User, people['student'][0])
        assert user.profile_image_url == url  # unchanged
        db.session.delete(db.session.get(StoredFile, int(url.split('/')[2])))
        user.profile_image_url = ''
        db.session.commit()


def test_officer_removes_and_adds_back_group_members(client, people):
    member_id = people['member'][0]
    log_in(client, people, 'exec')
    assert client.post(f'/chat/room/medicine/members/{member_id}', json={'action': 'remove'}).status_code in (403, 404)
    log_in(client, people, 'officer')
    assert client.post(f'/chat/room/medicine/members/{member_id}', json={'action': 'remove'}).get_json()['removed'] is True
    # Can't remove someone from a group they were never in.
    assert client.post(f'/chat/room/law/members/{member_id}', json={'action': 'remove'}).status_code == 404
    log_in(client, people, 'member')
    assert b'"medicine"' not in client.get('/chat').data
    assert client.get('/chat/room/medicine/messages').status_code == 404
    assert client.get(f'/chat/{people["law"][0]}/messages').status_code == 200  # private messages still work
    log_in(client, people, 'officer')
    assert b'"removed": [' in client.get('/chat').data or b'"removed":[' in client.get('/chat').data
    client.post(f'/chat/room/medicine/members/{member_id}', json={'action': 'add'})
    log_in(client, people, 'member')
    assert client.get('/chat/room/medicine/messages').status_code == 200


def test_team_members_create_their_own_group_chats(client, people):
    from app import ChatGroup, ChatGroupMember
    member, law, outreach = people['member'][0], people['law'][0], people['outreach'][0]
    log_in(client, people, 'student')
    assert client.post('/chat/groups', json={'name': 'Nope', 'members': [member]}).status_code == 403

    log_in(client, people, 'member')
    assert client.post('/chat/groups', json={'name': '', 'members': [law]}).status_code == 400
    assert client.post('/chat/groups', json={'name': 'Solo', 'members': []}).status_code == 400
    # Students can't be added to a group.
    assert client.post('/chat/groups', json={'name': 'Kids', 'members': [people['student'][0]]}).status_code == 400
    room = client.post('/chat/groups', json={'name': 'Science fair crew', 'members': [law]}).get_json()['room']
    assert client.post(f'/chat/room/{room}/messages', json={'message': 'Hi crew!'}).status_code == 201

    log_in(client, people, 'law')
    assert b'Science fair crew' in client.get('/chat').data
    assert client.get(f'/chat/room/{room}/messages').get_json()['messages'][0]['message'] == 'Hi crew!'
    assert client.post(f'/chat/groups/{room}/members', json={'members': [outreach]}).status_code == 403  # not the maker

    log_in(client, people, 'outreach')
    assert b'Science fair crew' not in client.get('/chat').data  # only members see it
    assert client.get(f'/chat/room/{room}/messages').status_code == 404

    log_in(client, people, 'officer')
    assert b'Science fair crew' in client.get('/chat').data  # the officer sees every group

    log_in(client, people, 'member')
    client.post(f'/chat/groups/{room}/members', json={'members': [outreach]})
    assert client.post(f'/chat/room/{room}/members/{outreach}', json={'action': 'remove'}).get_json()['removed']
    log_in(client, people, 'law')
    client.post(f'/chat/groups/{room}/leave')
    assert client.get(f'/chat/room/{room}/messages').status_code == 404
    log_in(client, people, 'member')
    client.post(f'/chat/groups/{room}/delete')
    with app.app_context():
        group_id = int(room[1:])
        assert db.session.get(ChatGroup, group_id) is None
        assert ChatGroupMember.query.filter_by(group_id=group_id).count() == 0
        assert ChatMessage.query.filter_by(room=room).count() == 0


def test_team_photos_accept_any_picture_and_keep_normal_ones_as_is(client, people):
    from PIL import Image
    from app import TeamMember
    log_in(client, people, 'officer')
    names = []
    for filename, data, expected_type in [
        ('IMG_2002.HEIC', heic_photo(), 'image/jpeg'),
        ('photo.png', None, 'image/png'),
    ]:
        if data is None:
            data = BytesIO()
            Image.new('RGB', (300, 300), (10, 200, 90)).save(data, 'PNG')
            data.seek(0)
        name = f'Drop Test {uuid4().hex[:6]}'
        names.append(name)
        client.post('/team/manage', data={'team_group': 'vp', 'name': name, 'position': 'VP',
                                          'image': (data, filename)}, content_type='multipart/form-data')
        with app.app_context():
            member = TeamMember.query.filter_by(name=name).first()
            stored = db.session.get(StoredFile, int(member.image_url.split('/')[2]))
            assert stored.content_type == expected_type
    with app.app_context():
        for name in names:
            member = TeamMember.query.filter_by(name=name).first()
            db.session.delete(db.session.get(StoredFile, int(member.image_url.split('/')[2])))
            db.session.delete(member)
        db.session.commit()


def test_chat_is_hidden_when_switched_off(client, people):
    app.config['CHAT_ENABLED'] = False
    log_in(client, people, 'officer')
    assert client.get('/chat').status_code == 404
    assert client.get('/chat/room/everyone/messages').status_code == 404
    assert '&#128172; Chat' not in client.get('/admin').get_data(as_text=True)
    client.get('/logout')
    log_in(client, people, 'member')
    assert client.get('/dashboard').headers['Location'].endswith('/my-list')
