from __future__ import annotations

import os
import uuid
import markdown
import boto3
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from config import Config
from extensions import db, jwt, cors
from models import Category, Post, Tag
from utils import normalize_database_url, parse_iso_datetime, slugify, utcnow

load_dotenv()

def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_url(app.config["SQLALCHEMY_DATABASE_URI"])

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=False,
    )

    s3_client = None
    if app.config.get("AWS_ACCESS_KEY_ID") and app.config.get("AWS_SECRET_ACCESS_KEY") and app.config.get("S3_BUCKET"):
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=app.config["AWS_ACCESS_KEY_ID"],
            aws_secret_access_key=app.config["AWS_SECRET_ACCESS_KEY"],
            region_name=app.config["AWS_REGION"],
        )

    with app.app_context():
        db.create_all()

    def serialize_post(post: Post, render_markdown: bool = True) -> dict:
        content = markdown.markdown(post.content, extensions=["extra", "sane_lists"]) if render_markdown else post.content
        return {
            "id": post.id,
            "title": post.title,
            "slug": post.slug,
            "content": content,
            "raw_content": post.content,
            "excerpt": post.excerpt,
            "created_at": post.created_at.isoformat() if post.created_at else None,
            "updated_at": post.updated_at.isoformat() if post.updated_at else None,
            "publish_at": post.publish_at.isoformat() if post.publish_at else None,
            "is_published": post.is_published,
            "image_url": post.image_url,
            "category": post.category.name if post.category else None,
            "tags": [tag.name for tag in post.tags],
        }

    def can_show(post: Post) -> bool:
        if not post.is_published:
            return False
        if post.publish_at is None:
            return True
        return post.publish_at <= utcnow()

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True})

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        username = data.get("username", "")
        password = data.get("password", "")
        if username != app.config["ADMIN_USERNAME"] or password != app.config["ADMIN_PASSWORD"]:
            return jsonify({"message": "Invalid credentials"}), 401
        token = create_access_token(identity=username)
        return jsonify({"access_token": token, "user": username})

    @app.get("/api/posts")
    def public_posts():
        posts = Post.query.order_by(Post.created_at.desc()).all()
        visible = [serialize_post(p) for p in posts if can_show(p)]
        return jsonify(visible)

    @app.get("/api/posts/<slug>")
    def public_post(slug: str):
        post = Post.query.filter_by(slug=slug).first_or_404()
        if not can_show(post):
            return jsonify({"message": "Not found"}), 404
        return jsonify(serialize_post(post))

    @app.get("/api/admin/posts")
    @jwt_required()
    def admin_posts():
        posts = Post.query.order_by(Post.created_at.desc()).all()
        return jsonify([serialize_post(p, render_markdown=False) for p in posts])

    @app.post("/api/admin/posts")
    @jwt_required()
    def create_post():
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        content = data.get("content") or ""
        if not title or not content:
            return jsonify({"message": "Title and content are required"}), 400

        base_slug = slugify(data.get("slug") or title)
        slug = base_slug
        counter = 2
        while Post.query.filter_by(slug=slug).first():
            slug = f"{base_slug}-{counter}"
            counter += 1

        category_name = (data.get("category") or "").strip()
        category = None
        if category_name:
            category = Category.query.filter_by(name=category_name).first()
            if not category:
                category = Category(name=category_name)
                db.session.add(category)

        tags = []
        for name in data.get("tags") or []:
            name = str(name).strip()
            if not name:
                continue
            tag = Tag.query.filter_by(name=name).first()
            if not tag:
                tag = Tag(name=name)
                db.session.add(tag)
            tags.append(tag)

        post = Post(
            title=title,
            slug=slug,
            content=content,
            excerpt=data.get("excerpt"),
            publish_at=parse_iso_datetime(data.get("publish_at")),
            is_published=bool(data.get("is_published")),
            image_url=data.get("image_url"),
            category=category,
            tags=tags,
        )
        db.session.add(post)
        db.session.commit()
        return jsonify(serialize_post(post, render_markdown=False)), 201

    @app.put("/api/admin/posts/<int:post_id>")
    @jwt_required()
    def update_post(post_id: int):
        post = Post.query.get_or_404(post_id)
        data = request.get_json(silent=True) or {}

        if "title" in data and data["title"]:
            post.title = data["title"].strip()

        if "slug" in data and data["slug"]:
            new_slug = slugify(data["slug"])
            existing = Post.query.filter(Post.slug == new_slug, Post.id != post.id).first()
            if existing:
                return jsonify({"message": "Slug already in use"}), 400
            post.slug = new_slug

        if "content" in data:
            post.content = data["content"] or ""

        post.excerpt = data.get("excerpt")
        post.publish_at = parse_iso_datetime(data.get("publish_at"))
        post.is_published = bool(data.get("is_published"))
        post.image_url = data.get("image_url")

        category_name = (data.get("category") or "").strip()
        if category_name:
            category = Category.query.filter_by(name=category_name).first()
            if not category:
                category = Category(name=category_name)
                db.session.add(category)
            post.category = category
        else:
            post.category = None

        tags = []
        for name in data.get("tags") or []:
            name = str(name).strip()
            if not name:
                continue
            tag = Tag.query.filter_by(name=name).first()
            if not tag:
                tag = Tag(name=name)
                db.session.add(tag)
            tags.append(tag)
        post.tags = tags

        db.session.commit()
        return jsonify(serialize_post(post, render_markdown=False))

    @app.delete("/api/admin/posts/<int:post_id>")
    @jwt_required()
    def delete_post(post_id: int):
        post = Post.query.get_or_404(post_id)
        db.session.delete(post)
        db.session.commit()
        return jsonify({"message": "Deleted"})

    @app.post("/api/admin/upload")
    @jwt_required()
    def upload_file():
        nonlocal s3_client
        if s3_client is None:
            return jsonify({"message": "S3 is not configured"}), 500

        if "file" not in request.files:
            return jsonify({"message": "No file uploaded"}), 400

        file = request.files["file"]
        if not file.filename:
            return jsonify({"message": "Empty filename"}), 400

        ext = os.path.splitext(file.filename)[1]
        key = f"uploads/{uuid.uuid4().hex}{ext}"

        extra_args = {}
        content_type = file.mimetype or ""
        if content_type:
            extra_args["ContentType"] = content_type

        s3_client.upload_fileobj(
            file,
            app.config["S3_BUCKET"],
            key,
            ExtraArgs=extra_args or None,
        )

        region = app.config["AWS_REGION"]
        bucket = app.config["S3_BUCKET"]
        url = f"https://{bucket}.s3.{region}.amazonaws.com/{key}"
        return jsonify({"url": url, "key": key})

    return app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
