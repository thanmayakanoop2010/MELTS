import os
import tempfile
from io import BytesIO
from uuid import uuid4

import pytest

from app import app, db as app_db


@pytest.fixture

def client():
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SESSION_COOKIE_SECURE'] = False
    with app.app_context():
        app_db.create_all()
        yield app.test_client()


def test_student_registration_logs_in_right_away(client):
    email = f'ava-{uuid4().hex[:8]}@student.com'
    response = client.post('/register', data={
        'first_name': 'Ava',
        'last_name': 'Student',
        'email': email,
        'password': 'StrongPass1!',
        'requested_role': 'student',
        'department': 'Science',
        'reason': ''
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        from app import User
        user = User.query.filter_by(email=email).first()
        assert user is not None
        assert user.approved is True
        assert user.role == 'student'

    response = client.get('/dashboard')
    assert response.status_code == 200
    assert b'student dashboard' in response.data.lower()

    with app.app_context():
        from app import User
        app_db.session.delete(User.query.filter_by(email=email).first())
        app_db.session.commit()


def test_student_cannot_access_admin_routes(client):
    with app.app_context():
        from app import User
        from werkzeug.security import generate_password_hash
        email = 'sam-role-access@student.com'
        existing = User.query.filter_by(email=email).first()
        if existing:
            app_db.session.delete(existing)
            app_db.session.commit()
        user = User(
            first_name='Sam',
            last_name='Student',
            email=email,
            password_hash=generate_password_hash('StrongPass1!'),
            requested_role='student',
            role='student',
            department='Technology',
            approved=True,
        )
        app_db.session.add(user)
        app_db.session.commit()

    client.post('/login', data={
        'email': 'sam-role-access@student.com',
        'password': 'StrongPass1!'
    }, follow_redirects=True)

    response = client.get('/admin')
    assert response.status_code == 403

    response = client.get('/chat')
    assert response.status_code == 403

    response = client.get('/members/1')
    assert response.status_code == 403

    response = client.get('/events')
    assert response.status_code == 200
    assert b'Add event' not in response.data

    response = client.get('/funding')
    assert response.status_code == 200
    assert b'Add funding opportunity' not in response.data


def test_officer_can_publish_division_post_with_image(client):
    from app import DivisionPage, Post, User
    from werkzeug.security import generate_password_hash

    email = f'post-officer-{uuid4().hex[:8]}@test.com'
    title = f'Medicine workshop {uuid4().hex[:6]}'
    with app.app_context():
        officer = User(
            first_name='MELTS',
            last_name='Officer',
            email=email,
            password_hash=generate_password_hash('StrongPass1!'),
            requested_role='officer',
            role='officer',
            department='Administration',
            approved=True,
        )
        app_db.session.add(officer)
        if not DivisionPage.query.filter_by(slug='medicine').first():
            app_db.session.add(DivisionPage(slug='medicine', name='Medicine', headline='Medicine updates',
                                            summary='Updates from Medicine.', description='Medicine division details.'))
        app_db.session.commit()

    client.get('/logout')
    client.post('/login', data={'email': email, 'password': 'StrongPass1!'}, follow_redirects=True)

    response = client.get('/post/create?department=Medicine&return_to=division:medicine')
    assert response.status_code == 200
    assert b'Upload image' in response.data
    assert b'Medicine' in response.data

    response = client.post('/post/create', data={
        'title': title,
        'content': 'A new division update.',
        'category': 'announcement',
        'department': 'Medicine',
        'status': 'published',
        'return_to': 'division:medicine',
        'image': (BytesIO(b'fake png data'), 'workshop.PNG'),
    }, content_type='multipart/form-data', follow_redirects=True)
    assert response.status_code == 200
    assert title.encode() in response.data
    assert b'<img class="post-image"' in response.data

    with app.app_context():
        post = Post.query.filter_by(title=title).first()
        assert post is not None
        assert post.department == 'Medicine'
        assert post.status == 'published'
        assert post.image_url.endswith('.png')
        image_url = post.image_url
        app_db.session.delete(post)
        app_db.session.delete(User.query.filter_by(email=email).first())
        app_db.session.commit()

    served = client.get(image_url)
    assert served.status_code == 200
    assert served.data == b'fake png data'
