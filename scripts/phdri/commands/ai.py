"""phd.py ai: evaluate machine-learning models."""


def register(group, cmd, A):
    def m():
        from phdri import aieval

        return aieval

    lst = lambda t: [x.strip() for x in t.split(",") if x.strip()] if t else []
    f, target, pos, seed, out = A("file"), A("--target", required=True), A("--positive", help="name of the positive class"), A("--seed", type=int, default=0), A("--out")
    grp, tim, drop, met = A("--group", help="column whose values must stay together"), A("--time", help="column that orders the rows"), A("--drop", metavar="COLUMNS"), A("--metric")
    g = group("ai", "Evaluate machine-learning models")
    cmd(g, "check", "Look for leakage and weak points in the data", lambda a: m().check(a.file, a.target, a.split, a.test_file, a.group, a.time), f, target, A("--split"), A("--test-file"), grp, tim)
    cmd(g, "split", "Set training and test rows apart", lambda a: m().split(a.file, a.target, a.out, a.test, a.valid, a.group, a.time, a.seed), f, target, A("--out", required=True), A("--test", type=float, default=.2), A("--valid", type=float, default=0.0), grp, tim, seed)
    cmd(g, "cv", "Compare models by nested cross-validation", lambda a: m().cross_validate(a.file, a.target, lst(a.models), a.split, a.group, a.time, lst(a.drop), a.metric, a.positive, a.folds, a.inner, a.seed, a.out), f, target, A("--models", default="baseline,linear,forest", help="baseline, linear, forest, boosting, svm"), A("--split"), grp, tim, drop, met, pos, A("--folds", type=int, default=5), A("--inner", type=int, default=3), seed, out)
    cmd(g, "test", "Score one chosen model on the test rows", lambda a: m().final_test(a.file, a.target, a.model, a.split, a.group, a.time, lst(a.drop), a.metric, a.positive, seed=a.seed, out=a.out, explain=a.explain, noise=a.robustness), f, target, A("--model", required=True), A("--split", default="split"), grp, tim, drop, met, pos, seed, out, A("--explain", action="store_true"), A("--robustness", action="store_true"))
    cmd(g, "scores", "AUC, calibration and threshold measures", lambda a: m().scores(a.file, a.target, a.score, a.other, a.positive, a.threshold, a.seed), f, target, A("--score", required=True, help="probability column, or one for each class"), A("--other", help="second model on the same cases"), pos, A("--threshold", type=float, default=.5), seed)
    cmd(g, "groups", "Compare errors between groups", lambda a: m().groups(a.file, a.target, a.prediction, a.group, a.positive, a.threshold, a.seed), f, target, A("--prediction", required=True), A("--group", required=True), pos, A("--threshold", type=float, default=.5), seed)
    cmd(g, "runs", "Compare models over folds, seeds or datasets", lambda a: m().runs(a.file, a.metric, a.model, a.block, a.train_share, a.reference, a.lower_is_better), f, A("--metric", default="score"), A("--model", default="model"), A("--block", default="fold"), A("--train-share", type=float), A("--reference", help="the full model, for an ablation"), A("--lower-is-better", action="store_true"))
    cmd(g, "explain", "Explain one prediction", lambda a: m().explain_case(a.file, a.target, a.model, a.row, a.split, lst(a.drop), a.positive, a.seed), f, target, A("--model", required=True), A("--row", type=int, required=True), A("--split", default="split"), drop, pos, seed)
    cmd(g, "report", "Draft the evaluation report from saved results", lambda a: m().report(a.out, a.title, a.cv, a.test, a.scores, a.groups, a.data), A("--title", required=True), A("--data"), A("--cv"), A("--test"), A("--scores"), A("--groups"), A("--out", required=True))
