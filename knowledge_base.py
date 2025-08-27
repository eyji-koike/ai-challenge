import glob
import os
import re
from typing import List, Tuple
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
import yaml


class KB:
    def __init__(self, root: str, industry: str, model_name: str = "all-MiniLM-L6-v2"):
        self.dir = os.path.join(root, industry)
        cfg_path = os.path.join(self.dir, "config.yml")
        if not os.path.exists(cfg_path):
            raise FileNotFoundError(f"Missing {cfg_path}")
        with open(cfg_path, "r", encoding="utf-8") as f:
            self.cfg = yaml.safe_load(f)
        src_dir = os.path.join(self.dir, "sources")
        paths = sorted(glob.glob(os.path.join(src_dir, "**", "*.*"), recursive=True))
        docs = []
        for p in paths:
            if os.path.isdir(p): continue
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            docs.append((p, txt))
        if not docs: raise RuntimeError(f"No sources in {src_dir}")
        self.chunks, self.meta = self._chunk_docs(docs)
        self.model = SentenceTransformer(model_name)
        self.emb = self.model.encode(self.chunks, normalize_embeddings=True, show_progress_bar=False)
        dim = self.emb.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(self.emb.astype(np.float32))


    def _chunk_docs(self, docs, size=420, overlap=60):
        chunks, meta = [], []
        for path, txt in docs:
            text = re.sub(r"\s+", " ", txt.strip())
            for i in range(0, len(text), size - overlap):
                part = text[i:i+size]
                if part:
                    chunks.append(part)
                    meta.append({"path": path, "offset": i})
        return chunks, meta


    def search(self, query: str, k: int = 5) -> List[str]:
        qv = self.model.encode([query], normalize_embeddings=True)
        D, I = self.index.search(qv.astype(np.float32), k)
        out = []
        for idx in I[0]:
            if idx == -1: continue
            out.append(self.chunks[idx])
        return out
