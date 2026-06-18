from app.domain.enums import Role, UserStatus
from app.domain.models import User
from app.repositories.direct_chat_repository import DirectChatRepository


def test_user_from_row_maps_enums_and_helpers():
    user = User.from_row(
        {
            "id": 1,
            "name": "Jan",
            "surname": "Kowalski",
            "email": "jan@example.com",
            "role": "admin",
            "status": "online",
            "created_at": None,
        }
    )
    assert user.is_admin
    assert user.role == Role.ADMIN
    assert user.status == UserStatus.ONLINE
    assert user.initials == "JK"
    assert user.full_name == "Jan Kowalski"


def test_direct_chat_pair_is_normalized():
    # order of participants must not matter for uniqueness
    assert DirectChatRepository._ordered(5, 2) == (2, 5)
    assert DirectChatRepository._ordered(2, 5) == (2, 5)


def test_status_labels_exist_for_all():
    for status in UserStatus:
        assert status.label
        assert status.dot_color.startswith("#")
