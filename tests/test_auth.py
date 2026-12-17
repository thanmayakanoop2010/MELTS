import os
import tempfile
from io import BytesIO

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


def test_student_registration_and_officer_approval(client):
    response = client.post('/register', data={
        'first_name': 'Ava',
        'last_name': 'Student',
        'email': 'ava@student.com',
        'password': 'StrongPass1!',
        'requested_role': 'student',
        'department': 'Science',
        'reason': 'I want access to student resources.'
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        from app import User
        user = User.query.filter_by(email='ava@student.com').first()
        assert user is not None
        assert user.approved is False

    response = client.post('/admin/approvals', data={
        'user_id': str(user.id),
        'role': 'student',
        'approve': 'approve',
        'department': 'Science'
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'approved' in response.data.lower() or b'approval' in response.data.lower()

    client.post('/login', data={
        'email': 'ava@student.com',
        'password': 'StrongPass1!'
    }, follow_redirects=True)

    response = client.get('/dashboard')
    assert response.status_code == 200
    assert b'student dashboard' in response.data.lower()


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


def test_officer_can_publish_division_post_with_image(client, tmp_path):
    from app import DivisionPage, Post, User
    from werkzeug.security import generate_password_hash

    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    with app.app_context():
        officer = User(
            first_name='MELTS',
            last_name='Officer',
            email='post-officer@test.com',
            password_hash=generate_password_hash('StrongPass1!'),
            requested_role='officer',
            role='officer',
            department='Administration',
            approved=True,
        )
        division = DivisionPage(
            slug='medicine',
            name='Medicine',
            headline='Medicine updates',
            summary='Updates from Medicine.',
            description='Medicine division details.',
        )
        app_db.session.add_all([officer, division])
        app_db.session.commit()

    client.post('/login', data={
        'email': 'post-officer@test.com',
        'password': 'StrongPass1!'
    }, follow_redirects=True)

    response = client.get('/post/create?department=Medicine&return_to=division:medicine')
    assert response.status_code == 200
    assert b'Upload image' in response.data
    assert b'Medicine' in response.data

    response = client.post('/post/create', data={
        'title': 'Medicine workshop',
        'content': 'A new division update.',
        'category': 'announcement',
        'department': 'Medicine',
        'status': 'published',
        'return_to': 'division:medicine',
        'image': (BytesIO(b'fake png data'), 'workshop.PNG'),
    }, content_type='multipart/form-data', follow_redirects=True)
    assert response.status_code == 200
    assert b'Medicine workshop' in response.data
    assert b'<img class="post-image"' in response.data

    with app.app_context():
        post = Post.query.filter_by(title='Medicine workshop').first()
        assert post is not None
        assert post.department == 'Medicine'
        assert post.status == 'published'
        assert post.image_url.endswith('.png')
