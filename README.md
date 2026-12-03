# Movie recommender system

Movie recommendation system based on deep learning and trained on the Netflix's catalogue up to 2017.

Dataset : https://www.kaggle.com/datasets/rounakbanik/the-movies-dataset

## Architecture

<img width="1416" height="1087" alt="architecture" src="https://github.com/user-attachments/assets/7b275013-5826-443c-a4ca-ebb7700f8a9b" />

Two-Tower architecture to learn from movies and users and simplify inference by calculating a new vector and checking cosine similarity.
The reranker used is a SetRank system to bypass positional bias from the first selection step.
## Performance

- Performance without reranking items:
<img width="3300" height="900" alt="training_curves" src="https://github.com/user-attachments/assets/e9bb56b7-bca0-4766-b4b5-abea0ca88a44" />

- Performance with reranking:
<img width="2475" height="600" alt="training_curves" src="https://github.com/user-attachments/assets/f2fc3d75-9552-42c3-b1af-33c5bfc8b287" />

- Role of the reranking:
<img width="1650" height="630" alt="reranker_comparison" src="https://github.com/user-attachments/assets/4c221380-15ed-42da-9725-b49cbbdee43b" />

## Inference (use)

A lite version of the trained model is available to try the system (replace the name in the recommender file to use it). You can also train another model from scratch or fine-tune this one on another dataset.
Recommender.py allows you to interact with the system in your cmd.
