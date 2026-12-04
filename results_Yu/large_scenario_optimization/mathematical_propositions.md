# Scenario-based optimality certification for the two-stage CVaR UAM model

This note states and proves the results behind algorithms A2 and A3
(`src/consensus_algorithm.py`, `src/scenario_decomposition.py`).

None of the results is new as a mathematical statement:
- the bound arguments are standard relaxations of nonanticipativity in
  stochastic programming (wait-and-see / perfect-information bounds, scenario
  grouping bounds);
- the CVaR step uses the textbook dual representation of CVaR (Rockafellar and
  Uryasev 2000, 2002; Shapiro, Dentcheva and Ruszczyński, *Lectures on
  Stochastic Programming*, ch. 6).

What is specific to this work is how they are combined for the CVaR-penalized
UAM model. That combination yields a certificate computed only from
independent scenario (or bundle) MILPs, with no extensive form.

## 1. The problem as implemented

The sign conventions and terms below were checked against
`aggregated_model.add_constraints_and_objective`.

**Scenarios and data.** Scenarios $s\in S$ have probabilities $\pi_s>0$ with
$\sum_s\pi_s=1$. The CVaR level is $\alpha\in(0,1)$ and the risk weight is
$\theta\ge 0$. Write $\bar\lambda=\theta/(1-\alpha)$.

**First stage.** The first-stage decision is $x=(x_0,n,b,q)$: the initial ready
fleet, the planned departures, the charging reservations, and the booking
protection. Its feasible set $X$ is given by the integrality of $x_0,n,b$, the
bounds, PlannedDepartureCapacity, BookingProtectionBalance and
ProtectedSeatCapacity. The first-stage cost is
$C_1(x)=c_0x_0+\sum c_b b_t+\sum c_n n_{dt}$.

**Second stage.** For scenario $s$, the recourse $y_s$ is feasible if
$(x,y_s)\in Y_s$ (all scenario rows, including integrality). The scenario profit
$P_s(y_s)$ is revenue minus charging, operating, emergency, adjustment and
unserved-passenger costs. The service loss is
$L_s(y_s)=\omega_B U^B_s+\omega_O U^O_s\ge 0$, so $L_s\le L^{\max}_s$, the loss
when every passenger is unserved.

**Original problem.**

$$
Z^*=\max_{x,\{y_s\},\zeta,\{\rho_s\}}\;
\sum_s\pi_s P_s(y_s)-C_1(x)-\theta\Big(\zeta+\frac{1}{1-\alpha}\sum_s\pi_s\rho_s\Big)
$$

subject to

$$
x\in X,\quad (x,y_s)\in Y_s,\quad \rho_s\ge L_s(y_s)-\zeta,\quad \rho_s\ge 0,\quad \zeta\in\mathbb R .
$$

**Booking protection.** $q$ appears only in first-stage rows, not in any
scenario row or in the objective.

**Scenario model.** The one-scenario model of scenario $s$ is the same model
built with scenario set $\{s\}$ and probability 1. It contains the first-stage
rows and the rows of scenario $s$. The validation script checks that the union of the
one-scenario models' rows is exactly the row set of the extensive form, in all
12 small cases.

**Assumption A.** For every $x\in X$ and every $s$, the recourse is feasible:
cancel every departure, charge nothing, serve nobody. The models are bounded,
because all integer variables have finite implied bounds and $\zeta$ can be
restricted (Lemma 1).

## 2. Lemma 1 (the VaR threshold)

For fixed losses $L=(L_s)$, the function

$$
g(\zeta)=\zeta+\tfrac{1}{1-\alpha}\sum_s\pi_s(L_s-\zeta)^+
$$

is convex and piecewise linear. Its minimum value is $\mathrm{CVaR}_\alpha(L)$,
attained at the $\alpha$-quantile $\mathrm{VaR}_\alpha(L)\in[\min_sL_s,\max_sL_s]$
(Rockafellar and Uryasev 2000). Hence:

- (a) in an optimal solution of the original problem, $\zeta$ can be taken to be
  the VaR and $\rho_s=(L_s-\zeta)^+$, so the objective equals
  $\sum\pi_sP_s-C_1-\theta\,\mathrm{CVaR}_\alpha(L)$;
- (b) restricting $\zeta$ to $[0,L^{\max}]$, with $L^{\max}=\max_sL^{\max}_s$,
  does not change $Z^*$.

## 3. Proposition 1 (the primal certificate)

**Statement.** Let $\hat x\in X$ be any integer first-stage plan. Let
$\hat y_s$ be any recourse with $(\hat x,\hat y_s)\in Y_s$ for every $s$. Set
$\hat\zeta=\mathrm{VaR}_\alpha(\hat L)$ and $\hat\rho_s=(\hat L_s-\hat\zeta)^+$.
Then $(\hat x,\hat y,\hat\zeta,\hat\rho)$ is feasible for the original problem,
and

$$
LB=\sum_s\pi_s\big(P_s(\hat y_s)-C_1(\hat x)\big)-\theta\,\mathrm{CVaR}_\alpha(\hat L)\;\le\;Z^* .
$$

$C_1$ is counted exactly once, because $\sum_s\pi_s=1$.

**Proof.**
- $\hat x\in X$, and every $(\hat x,\hat y_s)\in Y_s$.
- $\hat\rho_s\ge\hat L_s-\hat\zeta$ and $\hat\rho_s\ge0$ hold by construction.
- The objective at this point is the expression above, by Lemma 1.
- A feasible point's objective cannot exceed the maximum. ∎

**How A2 produces such a point.**
1. The consensus plan is repaired by a small MILP over the first-stage rows only.
   Its output satisfies $X$ by construction.
2. Each recourse $\hat y_s$ is a HiGHS incumbent of scenario $s$'s model with
   $(x_0,n,b)$ fixed to $\hat x$. It is feasible even when the solve stops at a
   time limit.
3. If a solve has no incumbent, it is retried with doubled time. Assumption A
   guarantees that a feasible point exists. No scenario is ever dropped.
4. The assembled vector is audited against every row, bound and integrality
   requirement of every scenario model, which together are exactly the rows of
   the extensive form. Its objective is recomputed from the audited vectors.

**Optimal risk-averse evaluation.** For a fixed $\hat x$, the best feasible
objective is $\max_{\zeta}\sum\pi_s\max_{y_s}[P_s-\bar\lambda(L_s-\zeta)^+]-C_1-\theta\zeta$.
Independently solving $\max P_s-\theta L_s$, as the first recourse pass does,
is only a feasible choice, not this maximum.

The **ζ refinement** is a block-coordinate ascent step on this objective:
1. Fix $\zeta$ at the current VaR.
2. Re-solve every scenario for $P_s-\bar\lambda(L_s-\zeta)^+$, warm-started from
   its current solution, and keep whichever solution is better at that $\zeta$.
3. Reset $\zeta$ to the new VaR.

Neither step can lower the objective.

## 4. Proposition 2 (independent-scenario bound)

**Statement.** Let

$$
V_s^{\rm ws}=\max\{P_s(y)-C_1(x)-\theta\zeta-\bar\lambda\rho:\;x\in X,\;(x,y)\in Y_s,\;\rho\ge L_s(y)-\zeta,\;\rho\ge0\},
$$

which is the one-scenario model with probability 1. Let $U_s\ge V_s^{\rm ws}$
be any valid upper bound, for example HiGHS's dual bound of a time-limited
solve. Then $Z^*\le\sum_s\pi_sV^{\rm ws}_s\le\sum_s\pi_sU_s$.

**Proof.**
- Take an optimal solution $(x^*,y^*,\zeta^*,\rho^*)$ of the original problem.
- Its objective can be written as
  $$
  \sum_s\pi_s\big[P_s(y^*_s)-C_1(x^*)-\theta\zeta^*-\bar\lambda\rho^*_s\big],
  $$
  using $\sum\pi_s=1$.
- For each $s$, the point $(x^*,y^*_s,\zeta^*,\rho^*_s)$ is feasible for
  scenario $s$'s problem, so each bracket is at most $V_s^{\rm ws}$. ∎

**Remark.** At the optimum of $V^{\rm ws}_s$, $\zeta=L_s$, because
$\bar\lambda>\theta$. So $V^{\rm ws}_s=\max P_s-C_1-\theta L_s$. The
independent bound replaces $\theta\,\mathrm{CVaR}$ by $\theta\,\mathbb E[L]$,
and lets every scenario choose its own first stage. Both relaxations cost
tightness, and Proposition 3 removes the first.

## 5. Proposition 3 (CVaR-dual scenario bound)

**Statement.** For $\lambda\in[0,\bar\lambda]$, let

$$
V_s(\lambda)=\max\{P_s(y)-C_1(x)-\lambda L_s(y):\;x\in X,\;(x,y)\in Y_s\}.
$$

Let

$$
\Lambda=\{\lambda\in[0,\bar\lambda]^S:\ \sum_s\pi_s\lambda_s=\theta\}.
$$

Then, for every $\lambda\in\Lambda$,

$$
Z^*\le\sum_s\pi_sV_s(\lambda_s).
$$

Moreover, if $U_s(\lambda_k)\ge V_s(\lambda_k)$ are valid upper bounds at
finitely many penalties $\lambda_k$, then $Z^*\le UB_{\rm cd}$, where

$$
UB_{\rm cd}=\min_t\Big\{\sum_s\pi_s\sum_kt_{sk}U_s(\lambda_k):\
t_{sk}\ge0,\ \sum_kt_{sk}=1,\ \sum_s\pi_s\sum_kt_{sk}\lambda_k=\theta\Big\}.
$$

**Proof.**
1. **Dual representation of CVaR.** For a discrete distribution,
   $$
   \mathrm{CVaR}_\alpha(L)=\max\Big\{\sum_s\pi_s\xi_sL_s:\ 0\le\xi_s\le\tfrac{1}{1-\alpha},\ \sum_s\pi_s\xi_s=1\Big\}.
   $$
   This is the LP dual of $\min_\zeta g(\zeta)$ in Lemma 1. Substituting
   $\lambda_s=\theta\xi_s$ gives
   $$
   \theta\,\mathrm{CVaR}_\alpha(L)=\max_{\lambda\in\Lambda}\sum_s\pi_s\lambda_sL_s .
   $$
   In particular, $\theta\,\mathrm{CVaR}_\alpha(L)\ge\sum_s\pi_s\lambda_sL_s$ for
   every $\lambda\in\Lambda$.
2. **Bound for one choice of λ.** Let $(x^*,y^*)$ be optimal. By Lemma 1(a),
   $$
   Z^*=\sum_s\pi_s\big(P_s(y^*_s)-C_1(x^*)\big)-\theta\,\mathrm{CVaR}_\alpha(L^*)
   \le\sum_s\pi_s\big(P_s(y^*_s)-C_1(x^*)-\lambda_sL_s(y^*_s)\big).
   $$
   Each term is at most $V_s(\lambda_s)$, because $(x^*,y^*_s)$ is feasible for
   scenario $s$.
3. **Convexity.** $V_s$ is a pointwise maximum of functions that are affine in
   $\lambda$, so it is convex. Hence, for
   $\lambda_s=\sum_kt_{sk}\lambda_k$ with convex weights $t$,
   $$
   V_s(\lambda_s)\le\sum_kt_{sk}V_s(\lambda_k)\le\sum_kt_{sk}U_s(\lambda_k).
   $$
   Every feasible $t$ of the LP therefore gives a $\lambda\in\Lambda$ and a valid
   bound, and the minimum is valid too. ∎

**Special cases.**
- $\lambda_s\equiv\theta$ gives Proposition 2. So $UB_{\rm cd}$ is never weaker
  than the independent bound computed from the same solves.
- With penalties $\{0,\bar\lambda\}$, the minimizing $t$ puts $\lambda=\bar\lambda$
  on a set of probability $1-\alpha$, namely the scenarios where the
  penalty-$\bar\lambda$ bound falls furthest below the penalty-0 bound, and
  $\lambda=0$ elsewhere. This mirrors the tail structure of CVaR.

**Implementation details.**
- `cvar_dual_bound` solves the LP.
- It clips and renormalizes the weights.
- It adds $|\sum\pi_s\lambda_s-\theta|\cdot L^{\max}$ to the bound to absorb
  floating-point residuals. Since $0\le L\le L^{\max}$, this keeps the bound
  valid.
- A2 computes $U_s(0)$ for every scenario. It computes $U_s(\bar\lambda)$ for
  the scenarios that together carry the largest losses, 30% of the probability
  by default. It computes $U_s(\theta)$ for the scenarios whose wait-and-see
  plans were used.
- Scenarios without a $\bar\lambda$ solve can only receive $\lambda\in[0,\theta]$.
  This weakens the bound but keeps it valid.

## 6. Proposition 4 (scenario-bundle bound)

**Statement.** Let $\{B_1,\dots,B_m\}$ be a partition of $S$, with
$P_b=\sum_{s\in B_b}\pi_s$. For $\lambda\in\Lambda$, let

$$
V_b(\lambda)=\max\Big\{\sum_{s\in B_b}\tfrac{\pi_s}{P_b}\big(P_s(y_s)-C_1(x)-\lambda_sL_s(y_s)\big):\ x\in X,\ (x,y_s)\in Y_s\ \forall s\in B_b\Big\}.
$$

This is one shared first stage per bundle, with conditional probabilities. Then

$$
Z^*\le\sum_bP_bV_b(\lambda)\le\sum_s\pi_sV_s(\lambda_s).
$$

**Proof.**
- **First inequality.** As in step 2 of the proof of Proposition 3, group the
  terms by bundle: $(x^*,\{y^*_s\}_{s\in B_b})$ is feasible for bundle $b$.
- **Second inequality.** Relaxing the shared $x$ inside a bundle into one copy
  per scenario can only increase the maximum. ∎

**Nested partitions (refinement).** If partition $\mathcal B'$ is coarser than
$\mathcal B$, meaning each $B'\in\mathcal B'$ is a union of blocks of
$\mathcal B$, then

$$
\sum_{b'}P_{b'}V_{b'}(\lambda)\le\sum_bP_bV_b(\lambda).
$$

The same argument applies: a merged bundle adds nonanticipativity
constraints. This holds for the exact values $V$. Time-limited HiGHS bounds
need not decrease monotonically, so A3 always keeps the best valid bound found.

**Implementation.** A bundle model is the original model built on the bundle's
scenarios with conditional probabilities, with $\zeta$ fixed at 0 and $\rho_s$
priced at $(\pi_s/P_b)\lambda_s$. Since $\rho_s\ge L_s$ is the only remaining
constraint on $\rho_s$, its optimal value is $\rho_s=L_s$.

The $\lambda$ used is the one returned by the scenario-level LP of
Proposition 3. It is feasible: in $\Lambda$ up to the residual term, which is
added to the bound.

## 7. Proposition 5 (the certificate)

**Statement.** Let LB be the objective of any audited feasible solution
(Proposition 1). Let UB be the minimum of the bounds of Propositions 2–4
computed so far. Then $LB\le Z^*\le UB$. If $LB>0$, the solution is within
$(UB-LB)/LB$ of optimal in relative terms.

This is the same convention HiGHS uses: $(\text{bound}-\text{incumbent})/|\text{incumbent}|$
for maximization. If $LB\le0$, only the absolute gap $UB-LB$ is reported.

**Proof.** The two inequalities are Propositions 1–4. ∎

**What the certificate does not rely on.** The consensus construction, the
repair and the choice of candidate policies are heuristics. The guarantee comes
only from the audited feasible solution and the valid bound. Averaging scenario
plans is not claimed to be an optimization method.

## 8. Remark on Lagrangian multipliers (tested, not used)

Dualizing $x_s=x$ and $\zeta_s=\zeta$ with multipliers $\mu_s$ satisfying
$\sum_s\pi_s\mu_s=0$ gives the standard Lagrangian bound (Carøe and Schultz 1999):
$$
Z^*\le\sum_s\pi_s\max\{f_s-\mu_s\cdot(x_s,\zeta_s)\},
$$
with $\zeta_s\in[0,L^{\max}]$ by Lemma 1(b).

`scenario_decomposition` implements this as `lagrange` mode. On the small
instance C01, multipliers built from LP reduced costs at the consensus plan gave
3,287, worse than $\mu=0$ (2,862). A few subgradient steps did not beat $\mu=0$
either.

Proposition 3 is in fact a Lagrangian bound restricted to the $\zeta$ coupling,
with the scenario problems re-parameterized by $\lambda_s=\theta+\mu_s$. It
chooses the multiplier exactly by a small LP over already-solved scenario
problems. That is why it is cheap.

## 8a. Proposition 6 (L-shaped bound on the LP relaxation; algorithm A2-LD)

Let $z=(x_0,n,b,\zeta)$ be the coupling variables and $X^{LP}$ the
first-stage polyhedron (first-stage rows over $(x_0,n,b,q)$, bounds,
$\zeta\in[0,L^{\max}]$), and let

$$V^{LP}_s(z)=\max\{f_s:\ \text{scenario } s\text{'s rows, integrality relaxed, coupling columns fixed at } z\},$$

with $f_s=P_s-C_1-\theta\zeta-\bar\lambda\rho_s$. Then $Z^*\le Z^{LP}=\max_{z\in X^{LP}}\sum_s\pi_sV^{LP}_s(z)$
(LP relaxation of the original problem; $\zeta\in[0,L^{\max}]$ by Lemma 1(b)).

$V^{LP}_s$ is concave and piecewise linear in $z$ (the optimal value of a
maximisation LP as a function of fixed columns, i.e. of its right-hand side),
and with $g^k_s=-(\text{reduced costs of the fixed columns})$ at an optimal
basis, $V^{LP}_s(z)\le V^{LP}_s(z^k)+g^k_s\cdot(z-z^k)$ for all $z$. Hence for
any set of evaluated points the master LP

$$M=\max\Big\{\sum_s\pi_s\eta_s:\ z\in X^{LP},\ \eta_s\le V^{LP}_s(z^k)+g^k_s\cdot(z-z^k)\ \forall k\Big\}\ \ge Z^{LP}\ \ge Z^*.$$

Deleting cuts only increases $M$, so any master value computed during the
method (with or without cut pruning) is a valid upper bound; the method keeps
the smallest. Recourse is feasible for every $z\in X^{LP}$ (Assumption A),
so no feasibility cuts are needed. In the scenario LPs the rows that involve
only first-stage columns (and booking protection, which appears in no other
row) are left free: the master imposes them, so $V^{LP}_s$ is unchanged on
$X^{LP}$, and a supergradient of the extended concave function is still a
valid cut there. This avoids false infeasibility when the master point
violates such a row within the master's own feasibility tolerance (observed
at 200 scenarios, violations ≤ 2.4·10⁻⁷). Numerical checks: 8 full-scale scenarios
(`validation/ld_check_S8.json`), direct EF LP 83,378.0, L-shaped bound
83,548.4 (+0.20%, stopping tolerance 0.3%); 50 scenarios, see §8b.

## 8b. Proposition 7 (Lagrangian bound with LP-derived multipliers)

For any multipliers $\mu_s\in\mathbb R^{\dim z}$ with $\sum_s\pi_s\mu_s=0$,

$$Z^*\le\sum_s\pi_s\,U_s(\mu_s),\qquad U_s(\mu_s)\ge\max\{f_s(x_s,\zeta_s,y_s)-\mu_s\cdot z_s:\ x_s\in X,\ (x_s,y_s)\in Y_s,\ \zeta_s\in[0,L^{\max}],\ \rho_s\ge L_s-\zeta_s,\ \rho_s\ge0\}.$$

*Proof.* At an optimal solution of the original problem ($\zeta^*\in[0,L^{\max}]$ by
Lemma 1(b)) put $z_s=z^*$ for all $s$; then $\sum_s\pi_s\mu_s\cdot z^*=0$, so
$Z^*=\sum_s\pi_s[f_s(z^*,y^*_s)-\mu_s\cdot z^*]\le\sum_s\pi_sU_s(\mu_s)$. ∎

Floating-point residuals of $\sum_s\pi_s\mu_s$ are absorbed by adding
$\sum_j|\sum_s\pi_s\mu_{sj}|\max|z_j|$ (`lagrangian_bound`), with $\max|z_j|$
from the column bounds and from single-sign first-stage rows.

*Choice of multipliers.* At an optimum $\bar z$ of the LP master, the cut duals
$w_k\ge0$ satisfy $\sum_{k\in K_s}w_k=\pi_s$; put
$g_s=\sum_{k\in K_s}w_kg^k_s/\pi_s$ and $\mu_s=g_s-\sum_r\pi_rg_r$. If the master is
solved to optimality, $\sum_s\pi_s g_s\in N_{X^{LP}}(\bar z)$ and with
**LP** subproblems the Lagrangian bound equals $Z^{LP}$ (each tilted
subproblem is maximised at $\bar z$ by the supergradient inequality and the
normal-cone condition). With **MILP** subproblems the bound can only be lower
than with LP subproblems for the same $\mu$, i.e. it closes part of the
scenario-level integrality gap while keeping the nonanticipativity prices of
the LP. Validity does not depend on the master being solved exactly: only
$\sum\pi_s\mu_s=0$ is used. On the 8-scenario check the Lagrangian bound
(120 s per subproblem) was 81,366.9, 2.4% below the LP bound. On the
50-scenario check (`validation/ld_check_S50.json`): direct EF LP 85,005.4
(3,342 s with 16 threads), L-shaped bound 85,115.7 (+0.13%, 41 iterations,
18 s), Lagrangian MILP bound 82,976.1 (90 s per subproblem; every
subproblem stopped at its time limit and its *dual* bound is used).

This is the classical Lagrangian (dual) decomposition of Carøe and Schultz
(1999) with multipliers warm-started from the LP relaxation; it is not new.

## 8c. Implementation note: no MIP starts in bound solves

With HiGHS 1.16 (highspy), a MIP start passed through `setSolution` can be
accepted as "feasible in the reduced space" with an objective that differs
from its true objective (observed: true 9,077.6, reduced-space −58,804.7).
The solver then prunes against that false incumbent and reports "Optimal"
with a dual bound that is **not valid** (scenario 4 of the 50-scenario
instance: 58,804.7 with the start, −6,846 without). Therefore:

- every solve whose dual bound enters a certificate (wait-and-see,
  CVaR-dual, Lagrangian, bundle) is run **without** a start;
- starts are used only for fixed-policy recourse solves, whose primal
  values are recomputed from the column values and audited row by row.

Bounds computed before this change used starts:
- **A2's CVaR-dual bound at 50 scenarios** was rerun without starts. The
  result was 86,140.8 (`A2_rerun/S50`), against 86,146.1 with starts.
- **The small-instance validation of §9 was not rerun.** Every bound there was
  still at or above the exact extensive-form optimum.

## 8d. Corollary 8 (ordering of the LP-based bounds)

Let $\mu$ be built from an optimal solution of the master of §8a (any
iteration, master solved to optimality, cuts $K$), with value $M$. Let
$D_{LP}(\mu)=\sum_s\pi_s\max_{z_s\in X^{LP}}[V^{LP}_s(z_s)-\mu_s\cdot z_s]$ and
$D_{MILP}(\mu)$ the same with the MILP subproblems of Proposition 7. Then

$$Z^*\le Z^{LP}\le D_{LP}(\mu)\le M,\qquad Z^*\le D_{MILP}(\mu)\le D_{LP}(\mu).$$

*Proof.* $Z^{LP}\le D_{LP}(\mu)$ and $Z^*\le D_{MILP}(\mu)$: Proposition 7
(weak duality, $\sum\pi_s\mu_s=0$). $D_{MILP}\le D_{LP}$: each MILP
subproblem is a restriction of its LP relaxation, with the same tilt.
$D_{LP}(\mu)\le M$: let $m_s(z)=\min_{k\in K_s}[V_s^{LP}(z^k)+g^k_s(z-z^k)]\ge V^{LP}_s(z)$
be the cut model. At the master optimum $\bar z$, $\eta_s=m_s(\bar z)$, $g_s$ is a
supergradient of $m_s$ at $\bar z$ (convex combination of active cuts,
complementary slackness), and $\bar g=\sum_r\pi_rg_r\in N_{X^{LP}}(\bar z)$
(master KKT). For $z\in X^{LP}$:
$m_s(z)-\mu_s z\le m_s(\bar z)-\mu_s\bar z+(g_s-\mu_s)(z-\bar z)=m_s(\bar z)-\mu_s\bar z+\bar g(z-\bar z)\le m_s(\bar z)-\mu_s\bar z$.
Weighting by $\pi_s$ and using $\sum\pi_s\mu_s=0$: $D_{LP}(\mu)\le\sum_s\pi_s m_s(\bar z)=M$. ∎

At exact L-shaped convergence $M=Z^{LP}$, so $D_{LP}(\mu)=Z^{LP}$: with LP
subproblems the multipliers reproduce the LP bound; all further tightening by
$D_{MILP}$ comes from scenario-level integrality. Only the first inequality of
each chain needs $\sum\pi_s\mu_s=0$; the ordering $D_{LP}\le M$ also needs the
master optimal and the solver's dual tolerances (checked numerically in §9a).

**Exact vs time-limited subproblems.** In the certificate $U_s$ is the
solver's *dual* bound. If subproblem $s$ stops at a time limit, $U_s$ is still
valid but may exceed the subproblem optimum, so $D_{MILP}\le D_{LP}$ is only
guaranteed for exact optima; every run records which subproblems were exact
(`lagrangian_subproblem_check`, `certificate_data.npz`).

## 8e. Certificate safeguards (implementation)

`run_a2ld` (since this revision):
1. **Lagrangian bound accepted only if every subproblem is consistent:**
   finite dual bound, no error, and dual bound ≥ the subproblem's own
   incumbent (maximization). Otherwise it is rejected and only the L-shaped
   bound is used.
2. **The final LB is the audited objective:** after the audit, LB is set to
   the objective *recomputed* from the assembled columns of every scenario
   (Rockafellar–Uryasev with ζ = empirical VaR), not to a solver value. Without
   a feasible audit there is no LB.
3. **Crossing bounds are rejected:** if LB > UB + 10⁻⁶·max(1,|UB|), the
   certificate status is `inconsistent`, no relative gap is reported and
   `target_met` is false.
4. **Reconstruction data:** `certificate_data.npz` stores the scenario
   probabilities, the multipliers $\mu_s$, the box $\max|z_j|$, every
   subproblem dual bound and status, and the audited $(P_s-C_1, L_s)$;
   `reconstruct_certificate.py` recomputes LB and UB from these alone.
5. **No MIP start** in any bound-producing solve (§8c); the Lagrangian pass
   previously passed a start that the solve already discarded, now none.

## 8f. Proposition 9 (valid fixed-policy bounds for out-of-sample evaluation)

For a fixed first stage $\hat x$ and $N$ out-of-sample scenarios,
$V(\hat x)=\max_{y,\zeta}\sum_s\pi_s(P_s-C_1)-\theta[\zeta+\sum_s\pi_s(L_s-\zeta)^+/(1-\alpha)]$.

*Lower bound.* Any recourse solutions $y_s$ give $V(\hat x)\ge\sum_s\pi_s(P_s-C_1)-\theta\,{\rm CVaR}_\alpha(L)$
(Lemma 1 with ζ = empirical VaR). Candidates from several solves are combined
by common-VaR coordination: with ζ fixed, each scenario keeps the candidate
maximizing $P_s-\bar\lambda(L_s-\zeta)^+$ (this cannot decrease
$-\theta\zeta+\sum\pi_s[\cdot]$), then ζ is re-optimized; the objective is
non-decreasing and the iteration stops at a fixed point.

*Upper bound.* By Proposition 3 with the first stage fixed,
$V(\hat x)\le\sum_s\pi_sU_s(\lambda_s)$ for every $\lambda$ with
$0\le\lambda_s\le\bar\lambda$, $\sum_s\pi_s\lambda_s=\theta$, where
$U_s(\lambda)$ is a dual bound of $\max\{P_s-C_1-\lambda L_s\}$ (recourse only).
Convex combinations of solved values are allowed because the *exact* penalized
value function $\Phi_s(\lambda)=\max_y\{P_s-C_1-\lambda L_s\}$ is convex in
$\lambda$ (a pointwise maximum of affine functions): for
$\lambda=\sum_kt_k\lambda_k$, $\Phi_s(\lambda)\le\sum_kt_k\Phi_s(\lambda_k)\le\sum_kt_kU_s(\lambda_k)$.
(The solver bounds $U_s(\cdot)$ themselves need not be convex.) The best
combination is the LP of Proposition 3. In practice
$\lambda_s=\bar\lambda$ on the ⌈(1−α)N⌉ largest-loss scenarios and 0 elsewhere.

*Residual (corrected).* With the LP's $\lambda^*$ and the incumbent recourse
values $(P^{\rm inc}_s,L^{\rm inc}_s)$, the gap decomposes exactly as
$$UB-LB=\sum_s\pi_s\big[U_s(\lambda^*_s)-(P^{\rm inc}_s-C_1-\lambda^*_sL^{\rm inc}_s)\big]
+\Big(\theta\,{\rm CVaR}_\alpha(L^{\rm inc})-\sum_s\pi_s\lambda^*_sL^{\rm inc}_s\Big).$$
Because $\sum_s\pi_s\lambda_sL_s\le\theta\,{\rm CVaR}_\alpha(L)$ for every
$0\le\lambda_s\le\bar\lambda$ with $\sum_s\pi_s\lambda_s=\theta$, the second term is
nonnegative, so the scenario residual sum is a **lower** bound on $UB-LB$, not an
upper bound (an earlier version of this note stated the reversed inequality).
The second term vanishes when $\lambda^*$ is a maximizer of the CVaR dual at the
incumbent losses. Scenarios with the largest absolute residual are re-optimized
(start-free, longer time limit).

*Paired comparison.* For policies A and B on the same scenarios the true
sample difference lies in $[LB_A-UB_B,\ UB_A-LB_B]$. Sampling error uses
$\phi^A_s=(P_s-C_1)-\theta{\rm VaR}_A-\bar\lambda(L_s-{\rm VaR}_A)^+$, whose mean is
exactly the empirical objective and which is the influence-function
representation of the CVaR estimator; the paired $t$ interval of
$\phi^A_s-\phi^B_s$ and a paired bootstrap that recomputes VaR/CVaR are reported,
and the combined interval adds the optimization gaps on each side.

## 8g. Early termination (optional, `--early-stop`)

After each stage that can change a bound (LP-rounded policy evaluated;
Lagrangian bound), if the running gap is ≤ the target, the current best
solution is audited and the certificate finalized as in §8e; the algorithm
stops if the **audited** gap is ≤ the target and continues otherwise.
Validity is unchanged: LB is an audited feasible objective and UB a valid
bound at the moment of stopping.

## 9a. Numerical validation of the final A2-LD (small instances)

`validate_a2ld_small.py` → `validation_a2ld/` (one folder per case with
`certificate_data.npz`, `lagrangian_early.npz`, `lagrangian_exact.npz`
holding probabilities, multipliers and every subproblem bound and status;
`summary.csv/json`). The 12 cases of §9 are reused; C12 is replaced by 7
equal-probability scenarios because the 8-scenario case was not proven
optimal in 1,800 s. The EF MILP is solved with HiGHS to a relative gap of
10⁻⁶ (11 cases "Optimal"; C12 stopped at the 10⁻⁶ gap, bound 2,943.802 vs
incumbent 2,943.800, 1,431 s); LB is compared with the EF **dual bound** and
UB with the EF **incumbent**. A2-LD runs with its final configuration
(LP-rounded policy, 90 s Lagrangian subproblems, ζ refinement, audit).
"Early" = L-shaped stopped after 2 iterations (M far above Z_LP); "exact" =
run to relative tolerance 10⁻⁷ (41–131 iterations). D_LP and D_MILP use the
multipliers of that run's final master; D_MILP subproblems are solved to
optimality (gap 0) and **all** of them were exact (no time limit reached), as
were all Lagrangian subproblems inside the final A2-LD runs. No MIP start is
used in any bound solve.

| Case | S | probs | α, θ | Z* (EF) | LB | UB | Z_LP | M (early) | D_LP (early) | D_MILP (early) | D_LP − Z_LP (exact) |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C01 base | 3 | unequal | 0.90, 22 | 2666.9 | 2537.4 | 2674.0 | 2923.3 | 7660.5 | 3248.1 | 3030.0 | −9e-13 |
| C02 | 5 | unequal | 0.90, 22 | 2601.2 | 2428.6 | 2638.7 | 2929.5 | 7860.1 | 3337.3 | 3049.1 | −5e-13 |
| C03 | 6 | equal | 0.90, 22 | 2423.4 | 2315.1 | 2456.3 | 2680.9 | 7781.9 | 3252.4 | 3034.0 | 6e-12 |
| C04 scarce chargers | 4 | unequal | 0.90, 22 | 116.6 | 8.1 | 193.0 | 717.0 | 5851.8 | 1568.0 | 1098.5 | 5e-12 |
| C05 scarce fleet | 4 | unequal | 0.90, 22 | 2001.3 | 1873.7 | 2018.2 | 2241.8 | 6990.0 | 2792.3 | 2561.1 | 7e-12 |
| C06 high demand | 4 | unequal | 0.90, 22 | 3887.0 | 3718.3 | 3950.2 | 4180.6 | 9150.5 | 4875.2 | 4645.7 | −8e-12 |
| C07 risk-neutral | 4 | unequal | 0.90, 0 | 2819.8 | 2613.6 | 2847.7 | 3080.2 | 7034.9 | 3710.1 | 3413.1 | 6e-11 |
| C08 | 4 | unequal | 0.80, 50 | 2997.6 | 2910.6 | 3002.0 | 3153.2 | 8096.8 | 3600.7 | 3418.9 | 2e-12 |
| C09 | 5 | unequal | 0.95, 100 | 1703.1 | 1598.0 | 1727.8 | 2029.5 | 6930.6 | 2335.2 | 2029.1 | 2e-11 |
| C10 booking 60% | 4 | unequal | 0.90, 22 | 5071.9 | 4967.8 | 5106.7 | 5326.1 | 10277.7 | 5832.2 | 5599.2 | 1e-04 |
| C11 scarce all | 4 | unequal | 0.90, 22 | −2504.8 | −2642.5 | −2476.4 | −1865.5 | −570.6 | −1057.7 | −1691.9 | 2e-12 |
| C12 | 7 | equal | 0.90, 22 | 2943.8 | 2809.5 | 3022.1 | 3291.9 | 8034.6 | 3697.3 | 3399.1 | 1e-11 |

All checks hold in all 12 cases (tolerance 10⁻⁶ relative):
- $LB\le Z^*\le UB$ for the final A2-LD; certificate status `valid`;
- $Z^*\le Z_{LP}\le M$ and $Z_{LP}\le D_{LP}(\mu)\le M$ for the early, exact
  and final-run multipliers; $Z^*\le D_{MILP}(\mu)\le D_{LP}(\mu)$;
- at exact convergence $|D_{LP}(\mu)-Z_{LP}|\le10^{-4}$ (relative ≤ 2·10⁻⁸)
  and $|M-Z_{LP}|\le10^{-5}$ relative;
- the A2-LD solution, written into the ORIGINAL extensive form, is feasible
  there and its objective equals the audited LB; the union of the scenario
  models' rows equals the EF rows;
- `reconstruct_certificate.py` reproduces LB and UB from the saved data alone.

What the table also shows (not a failure, but a limitation): the bound side is
tight (UB within 0.15–2.7% of |Z*| except C04, 65.5% on a tiny objective of
116.6), while the LP-rounded policy can be weak when the instance is very
scarce (C04: LB 8.1 vs Z* 116.6). On the remaining cases the true gap of LB
is 2.1–7.3% of |Z*|. The certificate is always valid; its width on small instances is
dominated by the policy, not by the bound. In C09 the early-multiplier
$D_{MILP}$ (2,029.1) is already below $Z_{LP}$ (2,029.5): integrality closes
more than the nonanticipativity mispricing costs.

## 9. Numerical validation (small instances)

`validate_small.py` covers 12 pilot-preset instances, written to
`validation/small_cases.csv`. They include:
- 3–8 scenarios;
- equal and unequal probabilities;
- scarce chargers, scarce fleet and scarce departures;
- high demand and a 60% booking share;
- risk-neutral, $\alpha=0.8$ with $\theta=50$, and $\alpha=0.95$ with $\theta=100$.

Each extensive form was solved to proven optimality (C12 hit its 1,800 s limit;
its incumbent is used).

Results in every case:
- $LB\le Z^*\le UB_{\rm ws}$ and $Z^*\le UB_{\rm cd}$;
- the A2 solution is feasible in the original extensive form, and its objective
  there equals LB;
- the union of the scenario models' rows equals the extensive form's rows.

**Bound tightness on these cases.**
- $UB_{\rm cd}$ was never above $UB_{\rm ws}$.
- It was much tighter whenever the CVaR term matters. The excess over $Z^*$ fell
  from 82.5% to 10.9% (C09) and from 32.8% to 9.3% (C06).
- It equals $UB_{\rm ws}$ in the risk-neutral case.
