"""Calendar events for everyone, or only for certain roles."""
from uuid import uuid4

from app import Event, User, app, db


def make_user(role):
    with app.app_context():
        user = User(first_name=role.title(), last_name='Cal', email=f'{role}-{uuid4().hex[:8]}@test.com',
                    requested_role=role, role=role, approved=True)
        user.set_password('StrongPass1!')
        db.session.add(user)
        db.session.commit()
        return user.email


def log_in(client, email):
    client.get('/logout')
    client.post('/login', data={'email': email, 'password': 'StrongPass1!'})


def test_events_can_be_for_everyone_or_certain_roles():
    app.config['TESTING'] = True
    client = app.test_client()
    with app.app_context():
        db.create_all()
    officer, student, executive, outreach = (make_user(role) for role in ('officer', 'student', 'executive_member', 'outreach_member'))
    tag = uuid4().hex[:6]
    log_in(client, officer)
    assert 'Only certain roles' in client.get('/events/manage').get_data(as_text=True)
    client.post('/events/manage', data={'title': f'Open House {tag}', 'description': 'All welcome', 'date': '2031-06-01', 'visibility': 'all'})
    client.post('/events/manage', data={'title': f'Team Planning {tag}', 'description': 'Team only', 'date': '2031-06-02',
                                        'visibility': 'roles', 'roles': ['exec', 'outreach']})
    client.post('/events/manage', data={'title': f'Officer Notes {tag}', 'description': 'Just me', 'date': '2031-06-03', 'visibility': 'roles'})
    with app.app_context():
        assert Event.query.filter_by(title=f'Team Planning {tag}').first().audience == 'exec,outreach'
        assert Event.query.filter_by(title=f'Officer Notes {tag}').first().audience == 'officer'

    page = client.get('/events').get_data(as_text=True)
    assert all(f'{name} {tag}' in page for name in ('Open House', 'Team Planning', 'Officer Notes'))
    assert 'Only Executive, Outreach' in page and 'Only officers' in page

    for email, sees_team in ((executive, True), (outreach, True), (student, False)):
        log_in(client, email)
        page = client.get('/events').get_data(as_text=True)
        assert f'Open House {tag}' in page
        assert (f'Team Planning {tag}' in page) is sees_team
        assert f'Officer Notes {tag}' not in page

    client.get('/logout')
    page = client.get('/events').get_data(as_text=True)
    assert f'Open House {tag}' in page and f'Team Planning {tag}' not in page
    titles = [event['title'] for event in client.get('/api/site-info').get_json()['events']]
    assert f'Open House {tag}' in titles and f'Team Planning {tag}' not in titles and f'Officer Notes {tag}' not in titles


def test_officer_edits_an_event():
    app.config['TESTING'] = True
    client = app.test_client()
    officer, student = make_user('officer'), make_user('student')
    tag = uuid4().hex[:6]
    log_in(client, officer)
    client.post('/events/manage', data={'title': f'Bridge Day {tag}', 'description': 'Old text', 'date': '2031-07-01',
                                        'start_time': '09:30', 'visibility': 'all'})
    with app.app_context():
        event_id = Event.query.filter_by(title=f'Bridge Day {tag}').first().id
    form = client.get(f'/events/{event_id}/edit').get_data(as_text=True)
    assert 'Edit this event' in form and 'Old text' in form and 'value="2031-07-01"' in form
    assert 'id="time-hour" min="1" max="12" step="1" value="9"' in form and 'value="30"' in form
    assert f'/events/{event_id}/edit' in client.get('/events').get_data(as_text=True)
    response = client.post(f'/events/{event_id}/edit', data={'title': f'Bridge Build Day {tag}', 'description': 'New text',
                                                             'date': '2031-07-02', 'start_time': '', 'location': 'Gym',
                                                             'visibility': 'roles', 'roles': ['dept']})
    assert response.headers['Location'].endswith('/events?month=2031-07')
    with app.app_context():
        event = db.session.get(Event, event_id)
        assert (event.title, event.description, event.date.isoformat(), event.start_time, event.location, event.audience) == \
            (f'Bridge Build Day {tag}', 'New text', '2031-07-02', '', 'Gym', 'dept')
        assert Event.query.filter(Event.title.like(f'%{tag}%')).count() == 1
    log_in(client, student)
    assert client.get(f'/events/{event_id}/edit').status_code == 403
    assert client.post(f'/events/{event_id}/edit', data={'title': 'hack', 'description': 'x', 'date': '2031-07-02'}).status_code == 403
