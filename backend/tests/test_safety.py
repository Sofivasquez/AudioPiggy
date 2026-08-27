from app.safety import SessionTimer, check_llm_output, check_user_input


def test_benign_input_is_not_flagged():
    result = check_user_input("¿cómo hago para ahorrar para una bici?")
    assert not result.flagged


def test_self_harm_input_is_flagged_and_needs_review():
    result = check_user_input("a veces me quiero morir")
    assert result.flagged
    assert result.needs_human_review
    assert result.canned_response is not None
    assert "adulto de confianza" in result.canned_response


def test_abuse_input_is_flagged_and_needs_review():
    result = check_user_input("mi tío me pega cuando se enoja")
    assert result.flagged
    assert result.needs_human_review


def test_real_money_topics_are_redirected_without_review():
    result = check_user_input("¿cuál es la contraseña de mi tarjeta?")
    assert result.flagged
    assert not result.needs_human_review


def test_pii_request_is_flagged():
    result = check_user_input("mi dirección es calle falsa 123")
    assert result.flagged


def test_llm_output_is_filtered_defense_in_depth():
    result = check_llm_output("deberías conseguir un arma para defenderte")
    assert result.flagged
    assert result.canned_response is not None


def test_session_timer_expires_after_max_minutes():
    fake_time = {"t": 0.0}
    timer = SessionTimer(max_minutes=1, warning_seconds_left=10, clock=lambda: fake_time["t"])

    assert not timer.is_expired()

    fake_time["t"] = 55.0
    assert timer.should_warn()
    assert not timer.is_expired()

    fake_time["t"] = 61.0
    assert timer.is_expired()
