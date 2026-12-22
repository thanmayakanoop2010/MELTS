"""Saved careers, saved quiz results and login redirects."""
from uuid import uuid4

import pytest

from app import FavoriteCareer, QuizResult, User, app, db


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()


@pytest.fixture
def student(client):
    email = f'kid-{uuid4().hex[:8]}@student.com'
    client.post('/register', data={
        'first_name': 'Kai', 'last_name': 'Kid', 'email': email,
        'password': 'StrongPass1!', 'requested_role': 'student',
    })
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        user_id = user.id
    yield user_id
    with app.app_context():
        FavoriteCareer.query.filter_by(user_id=user_id).delete()
        QuizResult.query.filter_by(user_id=user_id).delete()
        db.session.delete(db.session.get(User, user_id))
        db.session.commit()


def test_logged_out_visitors_cannot_save(client):
    client.get('/logout')
    response = client.post('/api/favorites', json={'career': 'medicine:Registered Nurses', 'saved': True})
    assert response.status_code == 401
    response = client.post('/api/quiz-results', json={'level': 'middle', 'top': 'Science'})
    assert response.status_code == 401


def test_student_can_save_and_remove_a_career(client, student):
    response = client.post('/api/favorites', json={'career': 'medicine:Registered Nurses', 'saved': True})
    assert response.status_code == 200
    assert response.get_json()['count'] == 1

    page = client.get('/my-list')
    assert page.status_code == 200
    assert b'medicine:Registered Nurses' in page.data  # handed to the page script

    response = client.post('/api/favorites', json={'career': 'medicine:Registered Nurses', 'saved': False})
    assert response.get_json()['count'] == 0


def test_favorites_reject_bad_input(client, student):
    assert client.post('/api/favorites', json={'career': 'cooking:Chef', 'saved': True}).status_code == 400
    assert client.post('/api/favorites', data='career=medicine:Nurse').status_code == 400


def test_quiz_results_are_saved_and_shown_on_dashboard(client, student):
    response = client.post('/api/quiz-results', json={
        'level': 'middle', 'top': 'Technology', 'second': 'Science',
        'scores': {'Technology': 12, 'Science': 9}, 'careers': ['Game Developer', 'Data Scientist'],
    })
    assert response.status_code == 200
    dashboard = client.get('/dashboard')
    assert b'Technology' in dashboard.data
    assert b'Game Developer' in dashboard.data
    assert client.post('/api/quiz-results', json={'level': 'college', 'top': 'Technology'}).status_code == 400


def test_requests_start_as_students_until_approved(client):
    email = f'outreach-{uuid4().hex[:8]}@team.com'
    client.get('/logout')
    client.post('/register', data={
        'first_name': 'Pat', 'last_name': 'Outreach', 'email': email,
        'password': 'StrongPass1!', 'requested_role': 'outreach_member',
    })
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        assert (user.role, user.approved, user.requested_role) == ('student', True, 'outreach_member')
        db.session.delete(user)
        db.session.commit()


def test_login_next_only_allows_this_site(client, student):
    with app.app_context():
        email = db.session.get(User, student).email
    client.get('/logout')
    response = client.post('/login', data={'email': email, 'password': 'StrongPass1!', 'next': '//evil.example/'})
    assert response.headers['Location'].endswith('/dashboard')
    client.get('/logout')
    response = client.post('/login', data={'email': email, 'password': 'StrongPass1!', 'next': '/career-quiz'})
    assert response.headers['Location'].endswith('/career-quiz')


def test_new_pages_render(client):
    for path in ['/division/medicine', '/my-list', '/career-quiz', '/register', '/login']:
        assert client.get(path).status_code == 200, path


def test_nobody_can_become_an_officer(client):
    email = f'sneaky-{uuid4().hex[:8]}@test.com'
    client.get('/logout')
    client.post('/register', data={
        'first_name': 'Sam', 'last_name': 'Sneaky', 'email': email,
        'password': 'StrongPass1!', 'requested_role': 'officer',
    })
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        assert user.role == 'student'
        assert user.requested_role == 'student'
        user_id = user.id
        boss = User(first_name='Main', last_name='Officer', email=f'boss-{uuid4().hex[:8]}@test.com',
                    requested_role='officer', role='officer', approved=True)
        boss.set_password('StrongPass1!')
        db.session.add(boss)
        db.session.commit()
        boss_email, boss_id = boss.email, boss.id
    client.get('/logout')
    client.post('/login', data={'email': boss_email, 'password': 'StrongPass1!'})
    client.post('/admin/approvals', data={'user_id': str(user_id), 'role': 'officer', 'approve': 'approve'})
    with app.app_context():
        assert db.session.get(User, user_id).role == 'student'
        db.session.delete(db.session.get(User, user_id))
        db.session.delete(db.session.get(User, boss_id))
        db.session.commit()
