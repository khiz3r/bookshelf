from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    books = db.relationship(
        "Book", backref="owner", lazy=True, cascade="all, delete-orphan"
    )


class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(200), default="")
    genre = db.Column(db.String(100), default="")
    format = db.Column(db.String(10), default="txt")  # "txt" or "md"
    content = db.Column(db.Text, default="")
    visibility = db.Column(db.String(10), default="private")  # "public" or "private"
    date_added = db.Column(db.DateTime, default=datetime.utcnow)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def to_dict(self):
        return {
            "title": self.title,
            "author": self.author,
            "genre": self.genre,
            "format": self.format,
            "content": self.content,
            "visibility": self.visibility,
            "date_added": self.date_added.isoformat() if self.date_added else None,
        }
