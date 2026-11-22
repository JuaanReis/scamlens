from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from scamLens import config

auth_config = config["auth"]

class UserProfileUpdateBody(BaseModel):
    name: str | None = Field(default=None, max_length=auth_config["max_name_length"])
    email: EmailStr | None = None
    current_password: str | None = Field(default=None, min_length=1)
    new_password: str | None = Field(default=None, min_length=1)

    @field_validator("current_password", "new_password")
    @classmethod
    def validate_password_size(cls, value: str | None) -> str | None:
        if value is not None and len(value.encode("utf-8")) > auth_config["max_password_bytes"]:
            raise ValueError(
                f"Senha excede o limite de {auth_config['max_password_bytes']} bytes"
            )
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()
        if not value:
            raise ValueError("Nome não pode ficar vazio")
        if len(value) > auth_config["max_name_length"]:
            raise ValueError("Nome excede o tamanho máximo permitido")
        return value

    @model_validator(mode="after")
    def validate_password_pair(self):
        if (self.current_password is None) != (self.new_password is None):
            raise ValueError("Para mudar a senha, informe a senha atual e a nova senha")
        return self
