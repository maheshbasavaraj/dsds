# Data Structure Design Studio (DSDS)

Learn **data structures** by choosing under changing constraints.

Progressive track:

1. Arrays / lists  
2. Linked lists  
3. Stack (LIFO)  
4. Queue (FIFO)  
5. Hash map & set  
6. Heap / priority queue  

Each step: read a small story → pick A–D → score **1–5** + plain-language feedback.

## Web app

```bash
cd "F:/AI Projects/dsds"
pip install -r requirements.txt
pip install -e .
uvicorn dsds.web.app:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**

### Deploy free (students can use it)

**Repo:** https://github.com/maheshbasavaraj/dsds

**One-click (Render Blueprint):**  
https://render.com/deploy?repo=https://github.com/maheshbasavaraj/dsds

Or manual:

1. [render.com](https://render.com) → sign in with GitHub  
2. **New → Web Service** → pick `maheshbasavaraj/dsds`  
3. Build: `pip install -r requirements.txt && pip install -e .`  
4. Start: `uvicorn dsds.web.app:app --host 0.0.0.0 --port $PORT`  
5. Plan: **Free** → Create  

Full steps + cold-start notes: **[DEPLOY.md](DEPLOY.md)**.

### Docker

```bash
docker build -t dsds .
docker run --rm -p 8000:8000 dsds
```

## CLI

```bash
python -m dsds list
python -m dsds run ds_arrays
python -m dsds run ds_stack --auto
python -m dsds validate
```

## Design rules (v0.3)

- Cases teach **structure choice** (array vs list vs stack vs queue vs map vs heap), not generic “product strategy.”
- Difficulty rises along the unit order.
- Wrong options are **plausible** student mistakes — not silly jokes.
- Language stays simple.
- Option letters are **shuffled** per question (stable seed) so the best answer is not always B/C.

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Health |
| GET | `/api/cases` | Catalog (curriculum order) |
| GET | `/api/cases/{id}` | Playable case (no answers; shuffled options) |
| POST | `/api/cases/{id}/answer` | Grade one choice |
| POST | `/api/cases/{id}/complete` | Full report + debrief |
