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


def test_parent_accounts_still_need_approval(client):
    email = f'parent-{uuid4().hex[:8]}@family.com'
    client.get('/logout')
    client.post('/register', data={
        'first_name': 'Pat', 'last_name': 'Parent', 'email': email,
        'password': 'StrongPass1!', 'requested_role': 'parent',
    })
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        assert user.approved is False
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
