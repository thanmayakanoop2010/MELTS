"""MELTS Study: practice, teacher classes, join codes and who can see students."""
from uuid import uuid4

import pytest

from app import StudyClass, StudyEnrollment, StudyQuestion, User, app, db


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()


def make_user(role, approved=True, requested=None):
    with app.app_context():
        user = User(first_name=role.title(), last_name='Study', email=f'{role}-{uuid4().hex[:8]}@test.com',
                    requested_role=requested or role, role=role, approved=approved)
        user.set_password('StrongPass1!')
        db.session.add(user)
        db.session.commit()
        return user.id, user.email


def log_in(client, email):
    client.get('/logout')
    client.post('/login', data={'email': email, 'password': 'StrongPass1!'})


def create_class(client, name='Intro to Medicine'):
    response = client.post('/study/classes', data={'name': name, 'subject': 'medicine'})
    assert response.status_code == 302
    class_id = int(response.headers['Location'].rstrip('/').split('/')[-1])
    with app.app_context():
        return class_id, db.session.get(StudyClass, class_id).join_code


def test_starter_questions_and_guest_page(client):
    with app.app_context():
        assert StudyQuestion.query.filter(StudyQuestion.starter_key.isnot(None)).count() >= 40
    page = client.get('/study').get_data(as_text=True)
    assert 'Log in to study' in page


def test_student_practices_and_sees_stats(client):
    _, email = make_user('student')
    log_in(client, email)
    page = client.get('/study').get_data(as_text=True)
    assert 'Join a class' in page and 'Create a class' not in page
    with app.app_context():
        question = StudyQuestion.query.filter_by(starter_key='math-1').first()
        qid, right = question.id, question.answer
    wrong = (right + 1) % 4
    result = client.post('/study/answer', json={'question_id': qid, 'choice': wrong}).get_json()
    assert result['correct'] is False and result['answer'] == right
    assert client.post(f'/study/save/{qid}').get_json() == {'saved': True}
    assert 'math-1' not in client.get('/study/practice?mode=errors').get_data(as_text=True)
    errors = client.get('/study/practice?mode=errors').get_data(as_text=True)
    assert '3x + 7 = 22' in errors
    assert client.post('/study/answer', json={'question_id': qid, 'choice': right}).get_json()['correct'] is True
    assert '3x + 7 = 22' not in client.get('/study/practice?mode=errors').get_data(as_text=True)
    assert '3x + 7 = 22' in client.get('/study/practice?mode=saved').get_data(as_text=True)
    # The answer never goes to the page before you answer.
    practice = client.get('/study/practice?subject=sat-math').get_data(as_text=True)
    assert '"answer"' not in practice and 'explanation' not in practice


def test_students_cannot_make_classes_and_teacher_request_needs_approval(client):
    client.post('/register', data={'first_name': 'Tess', 'last_name': 'T', 'email': f't-{uuid4().hex[:6]}@x.com',
                                   'password': 'StrongPass1!', 'requested_role': 'teacher'})
    assert 'waiting for an officer' in client.get('/study').get_data(as_text=True)
    assert client.post('/study/classes', data={'name': 'Nope', 'subject': 'law'}).status_code == 403
    assert client.post('/study/questions', data={'subject': 'law', 'prompt': 'x', 'choice_0': 'a', 'choice_1': 'b', 'answer': 0}).status_code == 403


def test_class_code_roster_privacy_and_officer_access(client):
    _, teacher_email = make_user('teacher')
    _, other_teacher_email = make_user('teacher')
    student_id, student_email = make_user('student')
    _, outsider_email = make_user('student')
    _, officer_email = make_user('officer')

    log_in(client, teacher_email)
    class_id, code = create_class(client)
    client.post(f'/study/class/{class_id}/posts', data={'title': 'Week 1: the heart', 'body': 'Read this'})
    client.post('/study/questions', data={'class_id': class_id, 'subject': 'medicine', 'prompt': 'Class only question?',
                                          'choice_0': 'Yes', 'choice_1': 'No', 'answer': 0, 'explanation': 'Because.'})

    # A student who isn't in the class can't open it or see its questions.
    log_in(client, outsider_email)
    assert client.get(f'/study/class/{class_id}').status_code == 404
    assert 'Class only question?' not in client.get('/study/practice').get_data(as_text=True)

    # Joining with the code (any case, with spaces) works.
    log_in(client, student_email)
    assert client.post('/study/join', data={'code': 'zzzzzz'}).headers['Location'].endswith('/study')
    response = client.post('/study/join', data={'code': f' {code.lower()} '})
    assert response.headers['Location'].endswith(f'/study/class/{class_id}')
    page = client.get(f'/study/class/{class_id}').get_data(as_text=True)
    assert 'Week 1: the heart' in page and 'Students (' not in page and code not in page
    assert 'Class only question?' in client.get(f'/study/practice?class={class_id}').get_data(as_text=True)
    # Students can't post, remove people or change the code.
    assert client.post(f'/study/class/{class_id}/posts', data={'title': 'hi'}).status_code == 404
    assert client.post(f'/study/class/{class_id}/code').status_code == 404

    # Another teacher can't see this class or its students.
    log_in(client, other_teacher_email)
    assert client.get(f'/study/class/{class_id}').status_code == 404

    # The class's teacher sees the student; so does the officer.
    log_in(client, teacher_email)
    assert 'Student Study' in client.get(f'/study/class/{class_id}?tab=people').get_data(as_text=True)
    log_in(client, officer_email)
    assert 'Officer view: every class' in client.get('/study').get_data(as_text=True)
    assert 'Student Study' in client.get(f'/study/class/{class_id}?tab=people').get_data(as_text=True)

    # Teacher removes the student, makes a new code (old one stops working), then deletes the class.
    log_in(client, teacher_email)
    client.post(f'/study/class/{class_id}/students/{student_id}/remove')
    with app.app_context():
        assert StudyEnrollment.query.filter_by(class_id=class_id).count() == 0
    client.post(f'/study/class/{class_id}/code')
    log_in(client, student_email)
    assert client.post('/study/join', data={'code': code}).headers['Location'].endswith('/study')
    log_in(client, teacher_email)
    client.post(f'/study/class/{class_id}/delete')
    with app.app_context():
        assert db.session.get(StudyClass, class_id) is None
        assert StudyQuestion.query.filter_by(prompt='Class only question?').count() == 0


def test_officer_approves_teacher(client):
    user_id, _ = make_user('student', requested='teacher')
    _, officer_email = make_user('officer')
    log_in(client, officer_email)
    assert 'Teacher: makes Study classes' in client.get('/admin/approvals').get_data(as_text=True)
    client.post('/admin/approvals', data={'user_id': user_id, 'approve': 'approve', 'role': 'teacher'})
    with app.app_context():
        assert db.session.get(User, user_id).role == 'teacher'


def test_officer_edits_about_story(client):
    _, student_email = make_user('student')
    _, officer_email = make_user('officer')
    log_in(client, student_email)
    assert client.get('/admin/about-story').status_code == 403
    assert 'How MELTS Started' in client.get('/about').get_data(as_text=True)
    log_in(client, officer_email)
    assert 'I started MELTS because' in client.get('/admin/about-story').get_data(as_text=True)
    client.post('/admin/about-story', data={'title': 'Why I started MELTS', 'story': 'First part.\n\nSecond part.', 'sign': 'T. A., Founder'})
    page = client.get('/about').get_data(as_text=True)
    assert 'Why I started MELTS' in page and '<p>Second part.</p>' in page and 'T. A., Founder' in page and '&#9998; Edit' in page
    founder = client.get('/api/site-info').get_json()['founder']
    assert founder['paragraphs'] == ['First part.', 'Second part.'] and founder['title'] == 'Why I started MELTS'
    # Put the default back so other tests see the original story.
    client.post('/admin/about-story', data={'title': '', 'story': '', 'sign': ''})


def test_events_news_and_impact_workshops_are_merged(client):
    _, officer_email = make_user('officer')
    assert client.get('/workshops').headers['Location'].endswith('/impact#workshops')
    assert client.get('/news').headers['Location'].endswith('/events#news')
    impact = client.get('/impact').get_data(as_text=True)
    assert 'id="workshops"' in impact and 'Impact &amp; Workshops' in impact
    log_in(client, officer_email)
    assert 'value="2031-05-04"' in client.get('/events/manage?date=2031-05-04').get_data(as_text=True)
    response = client.post('/events/manage', data={'title': 'Science Fair Night', 'description': 'Come see projects',
                                                  'date': '2031-05-04', 'start_time': '18:30', 'location': 'Gym'})
    assert response.headers['Location'].endswith('/events?month=2031-05')
    page = client.get('/events').get_data(as_text=True)
    assert 'Science Fair Night' in page and '6:30 PM' in page and 'id="news"' in page and 'melts-calendar' in page
    feed = client.get('/api/site-info').get_json()
    event = next(item for item in feed['events'] if item['title'] == 'Science Fair Night')
    assert event['date'] == '2031-05-04' and event['time'] == '18:30'
    assert 'news' in feed
