import { useEffect, useMemo, useState } from "react";
import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

const emptyForm = {
  title: "",
  slug: "",
  excerpt: "",
  content: "",
  category: "",
  tags: "",
  publish_at: "",
  is_published: false,
  image_url: ""
};

export default function App() {
  const [token, setToken] = useState(localStorage.getItem("cms_token") || "");
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [posts, setPosts] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [status, setStatus] = useState("");

  const client = useMemo(() => {
    const instance = axios.create({ baseURL: API_BASE_URL });
    if (token) {
      instance.defaults.headers.common.Authorization = `Bearer ${token}`;
    }
    return instance;
  }, [token]);

  async function fetchPosts() {
    if (!token) return;
    try {
      const res = await client.get("/api/admin/posts");
      setPosts(res.data);
    } catch (err) {
      setStatus(err.response?.data?.message || "Failed to load posts");
    }
  }

  useEffect(() => {
    fetchPosts();
  }, [token]);

  async function handleLogin(e) {
    e.preventDefault();
    setStatus("");
    try {
      const res = await axios.post(`${API_BASE_URL}/api/auth/login`, { username, password });
      setToken(res.data.access_token);
      localStorage.setItem("cms_token", res.data.access_token);
      setPassword("");
      setStatus("Logged in");
    } catch (err) {
      setStatus(err.response?.data?.message || "Login failed");
    }
  }

  function handleLogout() {
    localStorage.removeItem("cms_token");
    setToken("");
    setPosts([]);
    setStatus("Logged out");
  }

  function updateField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function populateForm(post) {
    setEditingId(post.id);
    setForm({
      title: post.title || "",
      slug: post.slug || "",
      excerpt: post.excerpt || "",
      content: post.raw_content || "",
      category: post.category || "",
      tags: (post.tags || []).join(", "),
      publish_at: post.publish_at ? post.publish_at.slice(0, 16) : "",
      is_published: !!post.is_published,
      image_url: post.image_url || ""
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyForm);
  }

  async function uploadImage(file) {
    const fd = new FormData();
    fd.append("file", file);
    const res = await client.post("/api/admin/upload", fd, {
      headers: { "Content-Type": "multipart/form-data" }
    });
    updateField("image_url", res.data.url);
    setStatus("Image uploaded");
  }

  async function submitPost(e) {
    e.preventDefault();
    setStatus("");
    const payload = {
      ...form,
      tags: form.tags.split(",").map((x) => x.trim()).filter(Boolean),
      publish_at: form.publish_at ? new Date(form.publish_at).toISOString() : null
    };

    try {
      if (editingId) {
        await client.put(`/api/admin/posts/${editingId}`, payload);
        setStatus("Post updated");
      } else {
        await client.post("/api/admin/posts", payload);
        setStatus("Post created");
      }
      resetForm();
      fetchPosts();
    } catch (err) {
      setStatus(err.response?.data?.message || "Save failed");
    }
  }

  async function removePost(id) {
    if (!window.confirm("Delete this post?")) return;
    try {
      await client.delete(`/api/admin/posts/${id}`);
      setStatus("Post deleted");
      fetchPosts();
      if (editingId === id) resetForm();
    } catch (err) {
      setStatus(err.response?.data?.message || "Delete failed");
    }
  }

  if (!token) {
    return (
      <div className="shell">
        <div className="card auth">
          <h1>CMS Admin</h1>
          <p>Render + Flask + Postgres</p>
          <form onSubmit={handleLogin} className="stack">
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Username" />
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password" />
            <button type="submit">Login</button>
          </form>
          {status && <p className="status">{status}</p>}
        </div>
      </div>
    );
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div>
          <h1>CMS Admin</h1>
          <p>{API_BASE_URL}</p>
        </div>
        <div className="row">
          <button className="secondary" onClick={fetchPosts}>Refresh</button>
          <button className="secondary" onClick={resetForm}>New</button>
          <button onClick={handleLogout}>Logout</button>
        </div>
      </header>

      {status && <div className="notice">{status}</div>}

      <div className="grid">
        <section className="card">
          <h2>{editingId ? "Edit Post" : "Create Post"}</h2>
          <form onSubmit={submitPost} className="stack">
            <input value={form.title} onChange={(e) => updateField("title", e.target.value)} placeholder="Title" required />
            <input value={form.slug} onChange={(e) => updateField("slug", e.target.value)} placeholder="Slug (optional)" />
            <textarea value={form.excerpt} onChange={(e) => updateField("excerpt", e.target.value)} placeholder="Excerpt" rows="3" />
            <textarea value={form.content} onChange={(e) => updateField("content", e.target.value)} placeholder="Markdown content" rows="12" required />
            <input value={form.category} onChange={(e) => updateField("category", e.target.value)} placeholder="Category" />
            <input value={form.tags} onChange={(e) => updateField("tags", e.target.value)} placeholder="Tags (comma separated)" />
            <label className="stack tight">
              <span>Publish at</span>
              <input type="datetime-local" value={form.publish_at} onChange={(e) => updateField("publish_at", e.target.value)} />
            </label>
            <label className="check">
              <input type="checkbox" checked={form.is_published} onChange={(e) => updateField("is_published", e.target.checked)} />
              <span>Published</span>
            </label>

            <label className="stack tight">
              <span>Image upload</span>
              <input type="file" accept="image/*" onChange={(e) => e.target.files?.[0] && uploadImage(e.target.files[0])} />
            </label>

            <input value={form.image_url} onChange={(e) => updateField("image_url", e.target.value)} placeholder="Image URL" />

            <div className="row">
              <button type="submit">{editingId ? "Update" : "Create"}</button>
              <button type="button" className="secondary" onClick={resetForm}>Clear</button>
            </div>
          </form>
        </section>

        <section className="card">
          <h2>Posts</h2>
          <div className="list">
            {posts.map((post) => (
              <article key={post.id} className="postItem">
                <div className="postMeta">
                  <strong>{post.title}</strong>
                  <span>/{post.slug}</span>
                </div>
                <div className="muted">
                  <span>{post.category || "No category"}</span>
                  <span>{post.is_published ? "Published" : "Draft"}</span>
                  <span>{post.publish_at || "No schedule"}</span>
                </div>
                <div className="tagRow">
                  {(post.tags || []).map((tag) => <span key={tag} className="tag">{tag}</span>)}
                </div>
                <div className="row">
                  <button className="secondary" onClick={() => populateForm(post)}>Edit</button>
                  <button className="danger" onClick={() => removePost(post.id)}>Delete</button>
                </div>
              </article>
            ))}
            {!posts.length && <p className="muted">No posts yet.</p>}
          </div>
        </section>
      </div>
    </div>
  );
}
