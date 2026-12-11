from app.core.relevance import founding_gaps


def test_location_is_not_founder_or_year():
    assert len(founding_gaps('Who founded Microsoft and in which year?', ['Microsoft was founded in Albuquerque, New Mexico.'])) == 2


def test_complete_founding_answer():
    assert not founding_gaps('Who founded Microsoft and in which year?', ['Microsoft was founded in 1975 by Bill Gates and Paul Allen.'])


def test_unrelated_question():
    assert not founding_gaps('What is Python?', ['A programming language.'])
