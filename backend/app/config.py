import os

# Dépôt GitHub (public) qui publie les versions : "compte/depot".
# Remplacé automatiquement par le workflow de publication ; modifiable aussi via la variable GRH_UPDATE_REPO.
UPDATE_REPO = os.environ.get("GRH_UPDATE_REPO", "OWNER/REPO")
