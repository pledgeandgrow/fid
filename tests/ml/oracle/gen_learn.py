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
from sklearn.mixture import GaussianMixture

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

# --- random forest (AI84 second slice) ---
# sklearn draws bootstrap rows from numpy's MT19937 and per-node features
# from the tree's own RNG; learn.fd's rf_fit(seed) reproduces neither. The
# deterministic comparison gives rf_fit_with sklearn's bootstrap rows. The
# "forest" case searches every feature and needs no order; "forest_sqrt"
# reads back sklearn's selected feature at every node and puts it first in
# that node's explicit order. Both compare every tree and the soft vote.
# This proves max_features < d without claiming parity of the random draws.
from sklearn.ensemble import RandomForestClassifier
from sklearn.ensemble._forest import _generate_sample_indices, _get_n_samples_bootstrap

def tree_dump(t):
    return {
        "node_count": int(t.node_count),
        "feature": [int(v) for v in t.feature],
        "threshold": fv(t.threshold),
        "children_left": [int(v) for v in t.children_left],
        "children_right": [int(v) for v in t.children_right],
        "value_cls": [int(np.argmax(t.value[i][0])) for i in range(t.node_count)],
    }

def tree_key(t):
    return (tuple(t.feature), tuple(t.threshold), tuple(t.children_left),
            tuple(t.children_right))

def selected_feature_orders(t, x, idx, max_depth):
    # rf_fit_with takes the draw order explicitly. Put sklearn's selected
    # feature first at each split-search node; max_features=1 then sees the
    # same candidate without claiming to reproduce sklearn's private RNG.
    d = x.shape[1]
    out = []
    def visit(node, rows, depth):
        pre_leaf = (depth >= max_depth or t.n_node_samples[node] < 2 or
                    t.impurity[node] <= np.finfo(np.float64).eps)
        if t.children_left[node] == -1 and pre_leaf:
            return
        perm = list(range(d))
        if t.children_left[node] != -1:
            a = int(t.feature[node])
            perm.remove(a)
            perm.insert(0, a)
        else:
            # A post-split leaf still consumes one permutation. It is a leaf
            # because every feature is constant on this node's rows.
            xf = x[rows].astype(np.float32)
            assert np.all(xf.max(axis=0) <= xf.min(axis=0) + 1e-7)
        out.extend(perm)
        if t.children_left[node] == -1:
            return
        mask = x[rows].astype(np.float32)[:, t.feature[node]] <= t.threshold[node]
        visit(t.children_left[node], rows[mask], depth + 1)
        visit(t.children_right[node], rows[~mask], depth + 1)
    visit(0, idx, 0)
    return out

rng = np.random.RandomState(19)
xr = np.concatenate([rng.randn(8, 3) * 0.9 + np.array([0.0, 0.0, 0.0]),
                     rng.randn(8, 3) * 0.9 + np.array([1.4, 1.0, 0.0]),
                     rng.randn(8, 3) * 0.9 + np.array([0.0, 1.5, 1.2])])
yr_ = np.array([0] * 8 + [1] * 8 + [2] * 8)
n_r, d_r, k_r = xr.shape[0], xr.shape[1], 3
rf_depth, rf_trees = 3, 5
rf = RandomForestClassifier(n_estimators=rf_trees, max_features=None,
                            max_depth=rf_depth, bootstrap=True,
                            random_state=9).fit(xr, yr_)
nboot = _get_n_samples_bootstrap(n_r, rf.max_samples, None)
samples, trees = [], []
for est in rf.estimators_:
    idx = _generate_sample_indices(est.random_state, n_r, nboot, None)
    w = np.bincount(idx, minlength=n_r).astype(np.float64)
    # no exact feature tie: the structure does not depend on the draw order
    for rs in range(12):
        alt = DecisionTreeClassifier(max_depth=rf_depth, random_state=rs).fit(
            xr, yr_, sample_weight=w)
        assert tree_key(alt.tree_) == tree_key(est.tree_), "feature tie in a tree"
    # the bootstrap rows repeated (the brief's form) build the same tree
    dup = DecisionTreeClassifier(max_depth=rf_depth, random_state=0).fit(xr[idx], yr_[idx])
    assert tree_key(dup.tree_) == tree_key(est.tree_)
    samples.append([int(v) for v in idx])
    trees.append(tree_dump(est.tree_))
# the soft vote, as RandomForestClassifier.predict_proba: the mean of the
# trees' class probabilities; query rows = the training rows plus 4 more
xq = np.concatenate([xr, np.array([[0.5, 0.5, 0.5], [1.5, 0.2, -0.3],
                                   [-0.4, 2.0, 1.0], [0.9, 1.1, 0.4]])])
proba = rf.predict_proba(xq)
manual = np.zeros_like(proba)
for est in rf.estimators_:
    manual += est.predict_proba(xq)
manual /= len(rf.estimators_)
assert np.array_equal(manual, proba)
out["cases"]["forest"] = {
    "x": fv(xr), "y": [int(v) for v in yr_], "n": n_r, "d": d_r, "k": k_r,
    "max_depth": rf_depth, "trees": rf_trees,
    "samples": samples, "tree": trees,
    "xq": fv(xq), "nq": int(xq.shape[0]),
    "proba": fv(proba),
    "pred": [int(v) for v in rf.predict(xq)],
}

# max_features='sqrt' is one feature here. Reuse the same five bootstrap
# draws and give rf_fit_with sklearn's selected feature at every node.
rf_sqrt = RandomForestClassifier(n_estimators=rf_trees, max_features="sqrt",
                                 max_depth=rf_depth, bootstrap=True,
                                 random_state=9).fit(xr, yr_)
sqrt_orders, sqrt_trees = [], []
for ti, est in enumerate(rf_sqrt.estimators_):
    idx = np.asarray(samples[ti], dtype=np.intp)
    sqrt_orders.append(selected_feature_orders(est.tree_, xr, idx, rf_depth))
    sqrt_trees.append(tree_dump(est.tree_))
sqrt_proba = rf_sqrt.predict_proba(xq)
out["cases"]["forest_sqrt"] = {
    "x": fv(xr), "y": [int(v) for v in yr_], "n": n_r, "d": d_r, "k": k_r,
    "max_depth": rf_depth, "trees": rf_trees, "max_features": 1,
    "samples": samples, "forders": sqrt_orders, "tree": sqrt_trees,
    "xq": fv(xq), "nq": int(xq.shape[0]),
    "proba": fv(sqrt_proba),
    "pred": [int(v) for v in rf_sqrt.predict(xq)],
}

# --- gaussian mixture, full covariance, EM ---
# sklearn's init_params='kmeans' takes the hard labels of
# KMeans(n_init=1, random_state) as the first responsibilities. The oracle
# runs that same KMeans, gives its centres as means_init, and checks that
# its labels are the nearest-centre assignment of those centres: learn.fd's
# gmm_fit_from(means0) starts from exactly those responsibilities (the
# weights and covariances from them, the means = means0, as sklearn's
# _initialize does with means_init). Defaults: reg_covar 1e-6, tol 1e-3 on
# the mean log-likelihood, max_iter 100. Tolerance 1e-6 on the parameters
# (summation order differs from numpy's BLAS), labels exact.
rng = np.random.RandomState(11)
xg = np.concatenate([
    rng.multivariate_normal([0.0, 0.0], [[1.0, 0.6], [0.6, 0.8]], 15),
    rng.multivariate_normal([2.5, 1.0], [[0.5, -0.2], [-0.2, 0.7]], 12),
    rng.multivariate_normal([1.0, 3.0], [[0.9, 0.0], [0.0, 0.3]], 13)])
kg = 3
km0 = KMeans(n_clusters=kg, n_init=1, random_state=0).fit(xg)
m0 = km0.cluster_centers_
near = np.argmin(((xg[:, None, :] - m0[None, :, :]) ** 2).sum(axis=2), axis=1)
assert np.array_equal(near, km0.labels_)
gmm = GaussianMixture(n_components=kg, covariance_type="full",
                      init_params="kmeans", means_init=m0,
                      random_state=0).fit(xg)
assert gmm.converged_
out["cases"]["gmm"] = {
    "x": fv(xg), "n": int(xg.shape[0]), "d": 2, "k": kg,
    "means0": fv(m0),
    "weights": fv(gmm.weights_),
    "means": fv(gmm.means_),
    "covariances": fv(gmm.covariances_),
    "labels": [int(v) for v in gmm.predict(xg)],
    "n_iter": int(gmm.n_iter_),
    "lower_bound": f(gmm.lower_bound_),
    "score": f(gmm.score(xg)),
}

# Exercise gmm_fit itself: first-k Lloyd initialisation, not a means0
# supplied by sklearn. Round-robin rows make the first three belong to
# different Gaussian blocks, with extra separation to avoid a borderline
# stopping decision. This scalar Python port has learn.fd's loop and
# summation order; the resulting centres seed sklearn's GaussianMixture.
# At tol=1e-8 all parameters agree, but the exact iteration count remains
# rounding-sensitive (the test checks convergence; the "gmm" case above
# checks its iteration count exactly).
def learn_kmeans(x, k, iters):
    n, d = x.shape
    rows = [[float(v) for v in row] for row in x]
    cent = [rows[c].copy() for c in range(k)]
    assign = [-1] * n
    for _ in range(iters):
        moved = False
        for i in range(n):
            best, bestd = 0, 0.0
            for c in range(k):
                dist = 0.0
                for a in range(d):
                    diff = rows[i][a] - cent[c][a]
                    dist = dist + diff * diff
                if c == 0 or dist < bestd:
                    best, bestd = c, dist
            if assign[i] != best:
                assign[i] = best
                moved = True
        sums = [[0.0] * d for _ in range(k)]
        counts = [0.0] * k
        for i in range(n):
            g = assign[i]
            counts[g] = counts[g] + 1.0
            for a in range(d):
                sums[g][a] = sums[g][a] + rows[i][a]
        for c in range(k):
            if counts[c] > 0.0:
                for a in range(d):
                    cent[c][a] = sums[c][a] / counts[c]
        if not moved:
            break
    return np.asarray(cent), np.asarray(assign)

xg_blocks = [xg[:15], xg[15:27], xg[27:]]
xg_own_blocks = [xg_blocks[0], xg_blocks[1] + np.array([3.0, 0.0]),
                 xg_blocks[2] + np.array([0.0, 3.0])]
xg_own = np.stack([block[i] for i in range(15) for block in xg_own_blocks if i < len(block)])
m0_own, km_labels_own = learn_kmeans(xg_own, kg, 300)
near_own = np.argmin(((xg_own[:, None, :] - m0_own[None, :, :]) ** 2).sum(axis=2), axis=1)
assert np.array_equal(near_own, km_labels_own)
gmm_own = GaussianMixture(n_components=kg, covariance_type="full",
                          init_params="kmeans", means_init=m0_own,
                          tol=1e-8, random_state=0).fit(xg_own)
assert gmm_own.converged_
out["cases"]["gmm_own_kmeans"] = {
    "x": fv(xg_own), "n": int(xg_own.shape[0]), "d": 2, "k": kg,
    "means0": fv(m0_own), "kmeans_labels": [int(v) for v in km_labels_own],
    "weights": fv(gmm_own.weights_),
    "means": fv(gmm_own.means_),
    "covariances": fv(gmm_own.covariances_),
    "labels": [int(v) for v in gmm_own.predict(xg_own)],
    "n_iter": int(gmm_own.n_iter_),
    "lower_bound": f(gmm_own.lower_bound_),
    "score": f(gmm_own.score(xg_own)),
}

with open("tests/ml/oracle/learn.json", "w") as fp:
    json.dump(out, fp, indent=1)
print("written tests/ml/oracle/learn.json")
