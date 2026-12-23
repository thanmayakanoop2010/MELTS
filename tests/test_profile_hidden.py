from uuid import uuid4

from app import User, app, db


def test_profile_is_gone_while_chat_is_off():
    app.config['TESTING'] = True
    app.config['CHAT_ENABLED'] = False
    client = app.test_client()
    with app.app_context():
        user = User(first_name='Pat', last_name='P', email=f'p-{uuid4().hex[:6]}@t.com', role='student',
                    requested_role='student', approved=True)
        user.set_password('StrongPass1!')
        db.session.add(user)
        db.session.commit()
        email = user.email
    client.post('/login', data={'email': email, 'password': 'StrongPass1!'})
    assert '>Profile</a>' not in client.get('/about').get_data(as_text=True)
    assert client.get('/profile').headers['Location'].endswith('/dashboard')
