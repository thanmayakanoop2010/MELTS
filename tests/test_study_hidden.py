from app import app


def test_study_is_hidden_when_switched_off():
    app.config['TESTING'] = True
    app.config['STUDY_ENABLED'] = False
    client = app.test_client()
    assert client.get('/study').status_code == 404
    assert client.get('/study/practice').status_code == 404
    home = client.get('/about').get_data(as_text=True)
    assert '>Study</a>' not in home
    assert 'value="teacher"' not in client.get('/register').get_data(as_text=True)
