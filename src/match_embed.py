import numpy as np

# query_emb: numpy matrix created from embed_images()
# db_embs: the entire db embeds as a matrix. Shape (N, 512) 
def find_matches(query_emb, db_embs, k=5):
	query = np.asarray(query_emb, dtype=np.float32).reshape(-1)

	# cosine similarity on each image in the db
	scores = db_embs @ query

	k = min(k, len(scores))
	top = np.argsort(-scores)[:k]

	# sort
	results = []
	for i in top:
		results.append((int(i), float(scores[i])))

	# Returns the k embeddings with most similarity
	return results