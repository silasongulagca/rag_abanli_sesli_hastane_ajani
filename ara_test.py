import chromadb
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("paraphrase-multilingual-mpnet-base-v2")
client = chromadb.PersistentClient(path="veriler/chroma_db")
k = client.get_collection("selcuk")

v = model.encode(["deri ve zührevi hastalıklar doktorlar"]).tolist()
r = k.query(query_embeddings=v, n_results=10)

for doc, dist, meta in zip(r["documents"][0], r["distances"][0], r["metadatas"][0]):
    print(f"dist={dist:.3f} | {meta.get('baslik','?')}")
    print(f"  {doc[:100]}")
    print()