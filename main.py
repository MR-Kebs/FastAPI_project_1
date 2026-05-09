from pathlib import Path
from fastapi import FastAPI, Request, Depends, Cookie, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from datetime import datetime

from database import engine, get_db, Base
import models
from auth import hash_password, verify_password

# Инициализация БД
Base.metadata.create_all(bind=engine)

app = FastAPI()
app.mount('/static', StaticFiles(directory='static'), name='static')
templates = Jinja2Templates(directory='templates')


def get_current_user_db(request: Request, db: Session = Depends(get_db)):
    """
    Получает текущего пользователя из БД по куки.
    Если пользователя нет — редиректит на логин.
    """
    username = request.cookies.get('session_user')
    if not username:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, detail="Not authenticated", headers={"location": "/login"})
    
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        response = RedirectResponse(url="/login", status_code=303)
        response.delete_cookie('session_user')
        return response 
        
    return user

def get_optional_user(request: Request, db: Session = Depends(get_db)):
    username = request.cookies.get('session_user')
    if username:
        return db.query(models.User).filter(models.User.username == username).first()
    return None


@app.get('/', response_class=HTMLResponse)
async def posts(request: Request, db: Session = Depends(get_db), user=Depends(get_optional_user)):
    all_posts = db.query(models.Post).order_by(models.Post.created_at.desc()).all()
    return templates.TemplateResponse(
        request=request,
        name='posts.html',
        context={'user': user, 'posts': all_posts}
    )

@app.get('/register', response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name='register.html',
        context={'error': None}
    )

@app.post('/register')
async def register(request: Request, db: Session = Depends(get_db),
                   username: str = Form(...), password: str = Form(...)):
    existing = db.query(models.User).filter_by(username=username).first()
    if existing:
        return templates.TemplateResponse(
            request=request,
            name='register.html',
            context={'error': 'Пользователь уже существует'}
        )
    user = models.User(username=username, password=hash_password(password))
    db.add(user)
    db.commit()
    return RedirectResponse('/login', status_code=302)

@app.get('/login', response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name='login.html',
        context={'error': None}
    )

@app.post('/login')
async def login(request: Request, db: Session = Depends(get_db),
                username: str = Form(...), password: str = Form(...)):
    user = db.query(models.User).filter_by(username=username).first()
    if not user or not verify_password(password, user.password):
        return templates.TemplateResponse(
            request=request,
            name='login.html',
            context={'error': 'Неверный логин или пароль'}
        )
    response = RedirectResponse('/', status_code=302)
    response.set_cookie('session_user', username)
    return response

@app.get('/logout')
async def logout():
    response = RedirectResponse('/', status_code=302)
    response.delete_cookie('session_user')
    return response


@app.get('/posts/new', response_class=HTMLResponse)
async def new_post_form(request: Request, current_user: models.User = Depends(get_current_user_db)):
    return templates.TemplateResponse(
        request=request,
        name='new_post.html',
        context={'user': current_user}
    )

@app.post('/posts/new')
async def create_post(request: Request, db: Session = Depends(get_db),
                      current_user: models.User = Depends(get_current_user_db),
                      title: str = Form(...), body: str = Form(...)):
    new_post = models.Post(
        title=title,
        body=body,
        created_at=datetime.now(),
        author_id=current_user.id
    )
    db.add(new_post)
    db.commit()
    return RedirectResponse('/', status_code=302)


@app.get('/posts/{post_id}', response_class=HTMLResponse)
async def view_post(request: Request, post_id: int, db: Session = Depends(get_db), user=Depends(get_optional_user)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    is_author = False
    if user and user.id == post.author_id:
        is_author = True
        
    return templates.TemplateResponse(
        request=request,
        name='post_detail.html',
        context={'user': user, 'post': post, 'is_author': is_author}
    )


@app.get('/posts/{post_id}/edit', response_class=HTMLResponse)
async def edit_post_form(request: Request, post_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    # Проверка авторства (403 Forbidden если не автор)
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
        
    return templates.TemplateResponse(
        request=request,
        name='edit_post.html',
        context={'user': current_user, 'post': post}
    )

@app.post('/posts/{post_id}/edit')
async def update_post(request: Request, post_id: int, db: Session = Depends(get_db),
                      current_user: models.User = Depends(get_current_user_db),
                      title: str = Form(...), body: str = Form(...)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
        
    post.title = title
    post.body = body
    db.commit()
    return RedirectResponse(f'/posts/{post_id}', status_code=302)

@app.post('/posts/{post_id}/delete')
async def delete_post(request: Request, post_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
        
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
        
    db.delete(post)
    db.commit()
    return RedirectResponse('/', status_code=302)