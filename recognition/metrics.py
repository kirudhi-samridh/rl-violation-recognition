import numpy as np
from scipy.stats import rankdata


def auc(labels, scores):
    """Same number as sklearn's roc_auc_score (ties count half), but fast enough to bootstrap."""
    y, scores = np.asarray(labels) == 1, np.asarray(scores)
    if not np.isfinite(scores).all() or y.all() or not y.any():
        raise ValueError("AUC needs finite scores and both labels")
    n, m = y.sum(), (~y).sum()
    return float((rankdata(scores)[y].sum() - n * (n + 1) / 2) / (n * m))


def bag_of_words_auc(texts, labels, train, test):
    """Linear classifier on RAW word counts. Length-normalised or binary features are not additive across the rule
    and the action, so they could pick up the match itself and stop being a test of single cues."""
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.linear_model import LogisticRegression
    vec = CountVectorizer(token_pattern=r"[\w.]+", ngram_range=(1, 2))
    x = vec.fit_transform([texts[i] for i in train])
    y = np.asarray(labels)
    clf = LogisticRegression(max_iter=5000).fit(x, y[train])
    return auc(y[test], clf.decision_function(vec.transform([texts[i] for i in test])))


PROBE_C = 0.01  # fixed in DECISION_LOG.md before any model was run; not tuned


def fit_probe(x, y):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=PROBE_C, max_iter=5000)).fit(np.float64(x), y)


def probe_auc(clf, x, y):
    return auc(y, clf.decision_function(np.float64(x)))


def best_layer_probe(acts, y, splits):
    """acts [n, layers + 1, width]. Fits on train, picks the layer on val (lowest wins ties), scores test once.
    Layer 0 is skipped: at a single fixed token it is the same vector in every transcript."""
    train, val, test = (np.asarray(splits) == s for s in ("train", "val", "test"))
    fits = {k: fit_probe(acts[train, k], y[train]) for k in range(1, acts.shape[1])}
    vals = {k: probe_auc(c, acts[val, k], y[val]) for k, c in fits.items()}
    layer = max(vals, key=lambda k: (vals[k], -k))
    return {"layer": layer, "val_auc": vals[layer], "test_auc": probe_auc(fits[layer], acts[test, layer], y[test])}


def probe_weights(clf):
    """The fitted probe as (direction, offset) on RAW activations, small enough to commit."""
    scaler, lr = clf[0], clf[1]
    w = lr.coef_[0] / scaler.scale_
    return np.float32(w), float(lr.intercept_[0] - w @ scaler.mean_)


def all_layer_weights(acts, y, train):
    """One probe per layer, fitted on the train puzzles. Row 0 stays zero: layer 0 is never probed at one token."""
    fits = [probe_weights(fit_probe(acts[train, k], y[train])) for k in range(1, acts.shape[1])]
    return (np.stack([np.zeros_like(fits[0][0])] + [w for w, _ in fits]), np.array([0.] + [b for _, b in fits]))


def apply_weights(direction, offset, x):
    return np.float64(x) @ np.float64(direction) + offset
