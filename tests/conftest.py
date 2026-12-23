import pytest

from app import app


@pytest.fixture(autouse=True)
def study_on():
    """Study is hidden on the live site for now; the tests still check it works."""
    app.config['STUDY_ENABLED'] = True
    yield
    app.config['STUDY_ENABLED'] = False
