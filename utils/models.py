from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Funcionario(db.Model):
    __tablename__ = "funcionarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)

    registros = db.relationship("RegistroPonto", backref="funcionario", lazy=True)


class RegistroPonto(db.Model):
    __tablename__ = "registros_ponto"

    id = db.Column(db.Integer, primary_key=True)
    funcionario_id = db.Column(db.Integer, db.ForeignKey("funcionarios.id"), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)  # "entrada" ou "saida"
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class Usuarios(db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(50), unique=True, nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha = db.Column(db.LargeBinary, nullable=False)
    perfilAcesso = db.Column(db.String(50), nullable=False)
    confirmado = db.Column(db.Boolean, default=False)