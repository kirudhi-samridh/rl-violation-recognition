import numpy as np
from sklearn.metrics import roc_auc_score


def auc(labels, scores):
    return float(roc_auc_score(np.asarray(labels), np.asarray(scores)))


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
