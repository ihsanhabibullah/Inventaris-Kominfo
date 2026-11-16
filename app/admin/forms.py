
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SubmitField
from wtforms.validators import (
    DataRequired,
    Length,
    ValidationError
)

from app.models import Room


class RoomForm(FlaskForm):

    room_code = StringField(
        "Kode Ruangan",
        validators=[
            DataRequired(message="Kode ruangan wajib diisi."),
            Length(
                max=20,
                message="Kode ruangan maksimal 20 karakter."
            )
        ]
    )

    room_name = StringField(
        "Nama Ruangan",
        validators=[
            DataRequired(message="Nama ruangan wajib diisi."),
            Length(
                max=100,
                message="Nama ruangan maksimal 100 karakter."
            )
        ]
    )

    description = TextAreaField(
        "Deskripsi",
        validators=[
            Length(
                max=1000,
                message="Deskripsi maksimal 1000 karakter."
            )
        ]
    )

    submit = SubmitField("Simpan Ruangan")

    def validate_room_code(self, field):
        room_code = field.data.strip().upper()

        existing_room = Room.query.filter_by(
            room_code=room_code
        ).first()

        if existing_room:
            raise ValidationError(
                "Kode ruangan sudah digunakan."
            )

        field.data = room_code

    def validate_room_name(self, field):
        field.data = field.data.strip()
