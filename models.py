from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from database import Base

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password = Column(String) # bcrypt-хэш
    

    posts = relationship("Post", back_populates="author")

class Post(Base):
    __tablename__ = 'post_item'
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    body = Column(Text)
    created_at = Column(TIMESTAMP)
    author_id = Column(Integer, ForeignKey('users.id'))
    

    author = relationship("User", back_populates="posts")