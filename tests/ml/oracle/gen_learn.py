# tests/ml/oracle/gen_learn.py — the oracle of tests/ml/test_learn.fd
# (aiml-roadmap AI84): scikit-learn's answers for the small fixed datasets
# of the test, hex-float exact. Deterministic: fixed data, k-means with the
# initial centroids given (the same seeding learn.fd documents).
import json
import numpy as np
from sklearn.linear_model import LinearRegression, Ridge, LogisticRegression
from sklearn.cluster import KMeans
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, confusion_matrix, r2_score,
                             mean_squared_error, roc_auc_score)
from sklearn.naive_bayes import GaussianNB
from sklearn.model_selection import cross_val_score, KFold
from sklearn.decomposition import PCA
from sklearn.tree import DecisionTreeClassifier

import struct

def f(x):
    # the oracle convention: the 64-bit IEEE pattern as 16 hex digits
    return struct.pack(">d", float(x)).hex()

def fv(v):
    return [struct.pack(">d", float(x)).hex() for x in np.asarray(v).ravel()]

out = {"name": "learn", "reference": "scikit-learn", "cases": {}}

# --- linear regression: 8 points in 2 dimensions, noiseless-ish ---
x = np.array([[0.5, 1.0], [1.2, -0.5], [2.0, 2.5], [2.8, 0.3],
              [3.5, 1.8], [4.1, -1.2], [5.0, 0.9], [5.7, 2.2]])
y = np.array([2.1, 0.4, 5.3, 3.2, 5.9, 1.2, 6.4, 8.0])
m = LinearRegression().fit(x, y)
out["cases"]["linreg"] = {
    "x": fv(x), "y": fv(y), "n": 8, "d": 2,
    "coef": fv(m.coef_), "intercept": f(m.intercept_),
    "pred": fv(m.predict(x)),
    "r2": f(r2_score(y, m.predict(x))),
}

# --- ridge, alpha 1.0, same data ---
r = Ridge(alpha=1.0).fit(x, y)
out["cases"]["ridge"] = {
    "coef": fv(r.coef_), "intercept": f(r.intercept_),
    "pred": fv(r.predict(x)),
}

# --- logistic regression: separable-ish binary set ---
xb = np.array([[0.0, 1.0], [1.0, 0.5], [2.0, 2.0], [0.5, 2.0],
               [3.0, 0.0], [3.5, 1.0], [4.0, 2.5], [2.5, 3.0],
               [1.5, 3.5], [4.5, 0.5]])
yb = np.array([0, 0, 0, 0, 1, 1, 1, 1, 0, 1])
lg = LogisticRegression(C=1e9, solver="lbfgs", max_iter=10000, tol=1e-12).fit(xb, yb)
out["cases"]["logreg"] = {
    "x": fv(xb), "y": [int(v) for v in yb], "n": 10, "d": 2,
    "coef": fv(lg.coef_), "intercept": f(lg.intercept_[0]),
    "pred": [int(v) for v in lg.predict(xb)],
    "acc": f(accuracy_score(yb, lg.predict(xb))),
    # the loss a perfect optimiser approaches, for the tolerance check:
    # mean negative log-likelihood of sklearn's own solution
    "loss_sk": f(-np.mean(yb * (xb @ lg.coef_.ravel() + lg.intercept_[0])
                        - np.logaddexp(0, xb @ lg.coef_.ravel() + lg.intercept_[0]))),
}

# --- k-means: 9 points in 3 clusters, initialised at rows 0..2 ---
xc = np.array([[0.0, 0.0], [0.2, 0.1], [-0.1, 0.3],
               [5.0, 5.0], [5.2, 4.8], [4.9, 5.1],
               [0.0, 5.0], [0.3, 5.2], [-0.2, 4.8]])
init = xc[:3].copy()
km = KMeans(n_clusters=3, init=init, n_init=1, max_iter=300, tol=0.0, algorithm="lloyd").fit(xc)
out["cases"]["kmeans"] = {
    "x": fv(xc), "n": 9, "d": 2, "k": 3,
    "centroids": fv(km.cluster_centers_),
    "labels": [int(v) for v in km.labels_],
}

# --- knn: the cluster data, k=3, leave-one-out style queries = training rows ---
kn = KNeighborsClassifier(n_neighbors=3).fit(xc, km.labels_)
out["cases"]["knn"] = {
    "pred": [int(v) for v in kn.predict(xc)],
    "acc": f(accuracy_score(km.labels_, kn.predict(xc))),
}

# --- metrics on fixed truth/pred ---
truth = np.array([0, 1, 2, 1, 0, 2, 2, 1, 0, 1, 2, 0])
pred = np.array([0, 1, 2, 0, 0, 2, 1, 1, 0, 2, 2, 0])
out["cases"]["metrics"] = {
    "truth": [int(v) for v in truth], "pred": [int(v) for v in pred], "nc": 3,
    "acc": f(accuracy_score(truth, pred)),
    "precision": fv(precision_score(truth, pred, average=None, zero_division=0)),
    "recall": fv(recall_score(truth, pred, average=None, zero_division=0)),
    "f1": fv(f1_score(truth, pred, average=None, zero_division=0)),
    "confusion": [int(v) for v in confusion_matrix(truth, pred).ravel()],
    "rmse": f(mean_squared_error(truth, pred) ** 0.5),
}
yr = np.array([2.1, 0.4, 5.3, 3.2])
pr = np.array([2.0, 0.6, 5.0, 3.4])
out["cases"]["reg_metrics"] = {
    "truth": fv(yr), "pred": fv(pr),
    "mse": f(mean_squared_error(yr, pr)),
    "rmse": f(mean_squared_error(yr, pr) ** 0.5),
    "r2": f(r2_score(yr, pr)),
}

# --- roc-auc: fixed binary truth and scores, ties included ---
at = np.array([0, 0, 1, 1, 0, 1, 0, 1, 1, 0])
asc = np.array([0.1, 0.4, 0.35, 0.8, 0.4, 0.2, 0.05, 0.9, 0.35, 0.7])
out["cases"]["rocauc"] = {
    "truth": [int(v) for v in at], "scores": fv(asc),
    "auc": f(roc_auc_score(at, asc)),
}

# --- gaussian naive bayes on the cluster data ---
nb = GaussianNB().fit(xc, km.labels_)
out["cases"]["nb"] = {
    "x": fv(xc), "y": [int(v) for v in km.labels_], "n": 9, "d": 2, "k": 3,
    "pred": [int(v) for v in nb.predict(xc)],
    "means": fv(nb.theta_),
    "vars": fv(nb.var_),
    "priors": fv(np.log(nb.class_prior_)),
}

# --- cross-validation: knn k=3 on the cluster data, 3 contiguous folds ---
# overlapping two-class data: cross-validation must make real errors,
# otherwise the harness check is vacuous
# seed 3: the tree's splits have no exact decrease ties (seed 42's did —
# a tie is implementation-defined even for sklearn)
rng = np.random.RandomState(3)
xo = np.concatenate([rng.randn(8, 2) * 0.8 + np.array([0.0, 0.0]),
                     rng.randn(8, 2) * 0.8 + np.array([1.5, 1.5])])
yo = np.array([0] * 8 + [1] * 8)
# NB: bare cv=4 would be StratifiedKFold for a classifier; the harness is
# the contiguous KFold, so the oracle must say so
sys = cross_val_score(KNeighborsClassifier(n_neighbors=3), xo, yo, cv=KFold(4))
cvs = sys
out["cases"]["kfold"] = {
    "x": fv(xo), "y": [int(v) for v in yo], "n": 16, "d": 2, "nc": 2,
    "folds": 4, "knn": 3,
    "scores": fv(cvs),
}

# --- pca on the overlapping data ---
pc = PCA().fit(xo)
out["cases"]["pca"] = {
    "x": fv(xo), "n": 16, "d": 2,
    "components": fv(pc.components_),
    "variances": fv(pc.explained_variance_),
    "ratio": fv(pc.explained_variance_ratio_),
    "mean": fv(pc.mean_),
}

# --- decision tree on the overlapping data, depth 3 ---
dt = DecisionTreeClassifier(max_depth=3, random_state=0).fit(xo, yo)
t = dt.tree_
out["cases"]["dtree"] = {
    "x": fv(xo), "y": [int(v) for v in yo], "n": 16, "d": 2, "k": 2,
    "max_depth": 3,
    "node_count": int(t.node_count),
    "feature": [int(v) for v in t.feature],
    "threshold": fv(t.threshold),
    "children_left": [int(v) for v in t.children_left],
    "children_right": [int(v) for v in t.children_right],
    "pred": [int(v) for v in dt.predict(xo)],
    # the majority class per node (argmax of value, lowest index on ties)
    "value_cls": [int(np.argmax(t.value[i][0])) for i in range(t.node_count)],
}

with open("tests/ml/oracle/learn.json", "w") as fp:
    json.dump(out, fp, indent=1)
print("written tests/ml/oracle/learn.json")
