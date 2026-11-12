
from app.models import User

user = User(
    full_name="Test User",
    username="test_user",
    role="admin"
)

user.set_password("PasswordContoh123")

print("Password hash:", user.password_hash)

print(
    "Password benar:",
    user.check_password("PasswordContoh123")
)

print(
    "Password salah:",
    user.check_password("PasswordSalah123")
)
