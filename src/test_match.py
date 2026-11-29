from embed import embed_images
from match_embed import find_matches
paths = ["test_images/testimg.png", "test_images/testimg_dif.png"]
db_embs = embed_images(["test_images/testimg.png", "test_images/testimg_dif.png"])
query_emb = embed_images(["test_images/testimg_copy.png"])[0]

matches = find_matches(query_emb, db_embs, k=2)

for i, score in matches:
    print(paths[i], "\t", score)