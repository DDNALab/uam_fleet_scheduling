# Exact computational reformulations of the duration-aggregated model

This note documents the reformulations used in `results_Yu/computational_improvements`.
They are implemented as switches of `src/aggregated_model.py` (`options=`), and the
integral recovery lives in `src/passenger_recovery.py`.

Every result below is an **exact** statement about the optimization problem: the
optimal value and the set of first-stage policies that can be optimal are unchanged.
None of them approximates the model.

The integrality arguments use standard tools of integer programming:
- recovery of an integral optimum through an objective-preserving transformation;
- total unimodularity of bipartite (network) matrices (Hoffman and Kruskal, 1956;
  Heller and Tompkins, 1956);
- integrality of transportation polytopes.

What is specific to this model is the following:
- checking that no other row couples the variables involved;
- the treatment of the CVaR term in the passenger-flow reformulation (§4.4).

The tools themselves are not new and are not claimed as a methodological
contribution.

## 1. The original aggregated formulation (F0)

### Sets

| Symbol | Meaning |
|---|---|
| $T=\{1,\dots,L\}$ | periods |
| $\mathcal D$ | destinations |
| $S$ | scenarios, with probabilities $p_s$ |
| $W_r=\{r,\dots,\min(L,r+\ell)\}$ | admissible departure periods of a request made in period $r$ |
| $G_s$ | charging groups of scenario $s$ |
| $H_s$ | charging durations of scenario $s$ |

A charging group $g\in G_s$ has:
- $N_{g}$ aircraft;
- arrival period $a_g$;
- duration $h_g$;
- energy $e_g$;
- feasible starts $\Theta_g=\{t: a_g\le t,\ t+h_g\le L\}$.

### Data

| Symbol | Meaning |
|---|---|
| $q^B_{rd}$ | booked requests; $q^O_{rds}$ on-demand requests, integers |
| $m$ | seats per aircraft ($=4$) |
| $J$ | hub take-off limit per period ($=17$) |
| $F$ | chargers ($=35$) |
| $\bar x$ | fleet cap ($=40$) |
| $\phi_d$ | fare to destination $d$ |
| $\kappa_d$ | flight cost to destination $d$ |
| $\pi_B,\pi_O$ | unserved penalties |
| $\omega_B,\omega_O$ | loss weights |
| $c^{x},c^{b},c^{n},c^{+},c^{-},c^{e}$ | fleet, reservation, commitment, add, cancel and emergency-charging costs |
| $P_t$ | electricity price |
| $\alpha,\theta$ | CVaR level and weight |

All costs are nonnegative. The full preset uses:
- $c^{x}=40$;
- $c^{b}=c^{n}=20$;
- $c^{+}=c^{-}=c^{e}=40$;
- $\pi_B=150$, $\pi_O=100$;
- $\omega_B=2$, $\omega_O=1$;
- $\theta=22$, $\alpha=0.9$.

### First-stage variables

| Variable | Type |
|---|---|
| $x_0\in\{0..\bar x\}$ | integer |
| $n_{dt}\in\mathbb Z_+$ | integer |
| $b_t\in\{0..F\}$ | integer |
| $q_{rdk}\ge0$ (booking protection) | continuous |

### Second-stage variables, per scenario $s$

| Variable | Meaning | Type in F0 |
|---|---|---|
| $A^0_s$ | deployed initial aircraft | integer |
| $\chi_{gts}$ | group-start flow | continuous |
| $w_{hts}$ | duration-start count | integer |
| $f_{dks}$ | realized flights | integer |
| $y^B_{rdks}, y^O_{rdks}$ | passenger allocation | integer |
| $\eta^B_{rds},\eta^O_{rds}$ | unserved passengers | integer |
| $b^+_{ts}$ | emergency charging units | integer |
| $v^+_{dks},v^-_{dks}$ | added / cancelled departures | integer |
| $C_{ks}, D_{ks}$ | completions, departures | continuous |
| $L_s$ | service loss | continuous |
| $\rho_s$ | CVaR excess | continuous |
| $\zeta$ | VaR | free continuous |

### Constraints, per scenario $s$ (row names as in the code)

| Constraint | Row name |
|---|---|
| $A^0_s\le x_0$ | DeployedInitialFleetLimit |
| $\sum_{t\in\Theta_g}\chi_{gts}\le N_g$ | GroupSize |
| $w_{hts}=\sum_{g:h_g=h,\ t\in\Theta_g}\chi_{gts}$ | DurationStartTotal |
| $O_{ts}:=\sum_{(h,\tau):\tau\le t<\tau+h}w_{h\tau s}\le b_t+b^+_{ts}$ | ChargerOccupancy |
| $b^+_{ts}\le F-b_t$ | EmergencyCapacityLimit |
| $C_{ks}=\sum_h w_{h,k-h,s}$ | CompletionDefinition |
| $D_{ks}=\sum_d f_{dks}$ | DepartureTotalDefinition |
| $\sum_{k'\le k}D_{k's}\le A^0_s+\sum_{k'\le k}C_{k's}$ | CumulativeFlow |
| $\sum_k D_{ks}=A^0_s+\sum_k C_{ks}$ | DepartureCompletionBalance |
| $\sum_k C_{ks}=\sum_{h,t}w_{hts}$ | CompletionStartBalance |
| $D_{ks}\le J$ | HubTakeoff |
| $f_{dks}=n_{dk}+v^+_{dks}-v^-_{dks}$ | CommitmentLink |
| $v^-_{dks}\le n_{dk}$ | CancellationLimit |
| $\sum_{k\in W_r}y^B_{rdks}+\eta^B_{rds}=q^B_{rd}$ | BookedBalance |
| $\sum_{k\in W_r}y^O_{rdks}+\eta^O_{rds}=q^O_{rds}$ | OndemandBalance |
| $\sum_{r:k\in W_r}(y^B_{rdks}+y^O_{rdks})\le m f_{dks}$ | SeatCapacity |
| $L_s=\omega_B\sum_{r,d}\eta^B_{rds}+\omega_O\sum_{r,d}\eta^O_{rds}$ | ServiceLoss |
| $\rho_s\ge L_s-\zeta$ | CVaRExcess |

The first-stage rows are PlannedDepartureCapacity, BookingProtectionBalance and
ProtectedSeatCapacity.

### Objective (maximize)

$$
\sum_s p_s\Pi_s - c^{x}x_0-\sum_t c^{b}b_t-\sum_{d,t}c^{n}n_{dt}
-\theta\Big(\zeta+\tfrac{1}{1-\alpha}\sum_s p_s\rho_s\Big),
$$

where the scenario profit is

$$
\Pi_s=\sum_{r,d,k}\phi_d(y^B_{rdks}+y^O_{rdks})-\sum_{g,t}e_gP_t\chi_{gts}
-\sum_{d,k}\kappa_d f_{dks}-c^{e}\sum_t b^+_{ts}
-\sum_{d,k}(c^{+}v^+_{dks}+c^{-}v^-_{dks})
-\pi_B\sum\eta^B_{rds}-\pi_O\sum\eta^O_{rds}.
$$

The fare $\phi_d$ depends on the destination only: it is the same for both
classes and for every request and departure period.

### Implementation note

Variables $f$, $v^\pm$ and $b^+$ are declared for every $(d,k)$ and every $t$.
$\chi$ is declared only for feasible $(g,t)$, $w$ only for $(h,t)$ with at least
one eligible group, and passenger variables only for positive requests and
admissible departures.

## 2. Stage 1: integrality that is implied or recoverable (F1)

F1 declares $v^\pm$, $b^+$ and $A^0$ continuous; everything else is as in F0.
The code switch is `relax_implied_integers`.

### Proposition 1 (adjustments, recoverable integrality)

**Assumptions.** $c^{+},c^{-}\ge0$. The variables $v^\pm_{dks}$ appear only in
CommitmentLink, CancellationLimit and the objective.

**Statement.** Take any solution feasible for F1 in which all other integer
variables of F0 are integral. Replacing

$$\hat v^+=(f-n)^+,\qquad \hat v^-=(n-f)^+$$

gives an integral solution that is feasible and has an objective at least as
large.

**Proof.**
1. From $v^+-v^-=f-n$ and $v^\pm\ge0$ we get $v^+\ge(f-n)^+$ and $v^-\ge(n-f)^+$,
   so $\hat v^\pm\le v^\pm$ componentwise.
2. CommitmentLink holds because $\hat v^+-\hat v^-=f-n$.
3. CancellationLimit holds because $\hat v^-=(n-f)^+\le n$, using $f\ge0$.
4. The objective changes by $c^{+}(v^+-\hat v^+)+c^{-}(v^--\hat v^-)\ge0$.
5. $\hat v^\pm$ are integral because $f$ and $n$ are integers. ∎

This is **recoverable**, not implied, integrality. A fractional pair such as
$v^+=v^-=0.5$ is feasible for F1, but it is never better than the recovered
point. If both costs are positive it is strictly worse, so every optimum of F1
already has $v^\pm=\hat v^\pm$.

### Proposition 2 (emergency charging, recoverable integrality)

**Assumptions.** $c^{e}\ge0$. The variable $b^+_{ts}$ appears only in
ChargerOccupancy, EmergencyCapacityLimit, its bounds $[0,F]$ and the objective.

**Statement.** For integral $w$ and $b$, the integral value

$$\hat b^+_{ts}=(O_{ts}-b_t)^+$$

is feasible, satisfies $\hat b^+\le b^+$, and therefore has an objective at least
as large.

**Proof.**
1. $O\le b+b^+$ and $b^+\ge0$ give $b^+\ge(O-b)^+=\hat b^+$.
2. Then $\hat b^+\le b^+\le F-b$, so EmergencyCapacityLimit holds, and
   ChargerOccupancy holds by construction.
3. $O_{ts}$ is a sum of integers, so $\hat b^+$ is integral.
4. All existing physical capacity rows are kept. ∎

### Proposition 3 (deployed initial fleet, implied integrality)

**Statement.** In every solution feasible for F1 with $f$ and $w$ integral,
$A^0_s$ is integral.

**Proof.** DepartureCompletionBalance, CompletionDefinition and
DepartureTotalDefinition give

$$A^0_s=\sum_{d,k}f_{dks}-\sum_{h,t}w_{hts}\in\mathbb Z. \qquad ∎$$

This is **implied** integrality, which is stronger than recoverable: no
recovery step is needed. The variables $C$ and $D$ were already continuous in
F0 and are implied integral by the same argument.

### Corollary (exactness of F1)

$z(\text{F1})=z(\text{F0})$. Applying the recoveries of Propositions 1–2 to an
optimal F1 solution gives an optimal F0 solution with the same first stage.
Every first-stage policy that is optimal in F0 is optimal in F1.

**Implementation.** `passenger_recovery.recover_implied`.

**Counts on T3.** The integer variables fall from 45,034 to 34,384 (−10,650):

| Block | Integer variables removed |
|---|---:|
| $v^+$ | 5,040 |
| $v^-$ | 5,040 |
| $b^+$ | 560 |
| $A^0$ | 10 |

**Limitations.** The argument breaks if any of the following holds:
- a cost $c^{+}$, $c^{-}$ or $c^{e}$ becomes negative (a subsidy);
- $v^\pm$ or $b^+$ enters another row, for example a budget on adjustments
  combined with other variables;
- $b^+$ is restricted to batch sizes, for example multiples of 2.

## 3. Optional first-stage reformulations (proved, not implemented)

### Proposition 4 ($x_0$)

**Assumptions.** $c^{x}\ge0$. $x_0$ appears only in
$A^0_s\le x_0\le\bar x$ and the objective.

**Statement.** In F1, $x_0$ may be declared continuous.

**Proof.** Given integral $A^0_s$ (Proposition 3), $\hat x_0=\max_s A^0_s$ is
integral, satisfies $\hat x_0\le x_0$, and is feasible. ∎

### Proposition 5 ($b_t$)

**Assumptions.** $c^{b},c^{e}\ge0$. $b_t$ appears only in ChargerOccupancy,
EmergencyCapacityLimit, $0\le b_t\le F$ and the objective.

**Statement.** Fix integral occupancies $O_{ts}\le F$. With $b^+$ at its
optimal value $(O_{ts}-b_t)^+$, the part of the objective that depends on $b_t$
is the cost

$$g_t(b)=c^{b}b+c^{e}\sum_s p_s(O_{ts}-b)^+,$$

which is convex and piecewise linear in $b$. Its breakpoints are the integers
$O_{ts}$, and the domain is $[0,F]$ with integer ends. Hence $g_t$ attains its
minimum over $[0,F]$ at an integer $\hat b$, with $g_t(\hat b)\le g_t(b^*)$
for any fractional $b^*$. Replacing $b^*$ by $\hat b$, together with
$\hat b^+=(O-\hat b)^+$, keeps feasibility because
$\hat b+\hat b^+=\max(\hat b,O)\le F$. It does not lower the objective. ∎

These two blocks together have only 57 integer variables (1 for $x_0$, 56 for
$b_t$). The reformulations are therefore documented but **not** used in the
experiments: their computational effect cannot be material, and adding them
would only add recovery steps.

## 4. Stage 2: exact passenger-flow reformulation (F2)

F2 is F1 with the changes below. The code switch is `passenger_flow`.

1. Declare $y^B,y^O,\eta^B,\eta^O$ continuous.
2. Add two integer variables per scenario, $U^B_s,U^O_s\in\mathbb Z_+$, with rows
   $U^B_s=\sum_{r,d}\eta^B_{rds}$ and $U^O_s=\sum_{r,d}\eta^O_{rds}$
   (UnservedBookedTotalDef and UnservedOndemandTotalDef).
3. Write the service loss and the unserved penalty through the totals:
   - $L_s=\omega_BU^B_s+\omega_OU^O_s$;
   - $\pi_B\sum\eta^B+\pi_O\sum\eta^O=\pi_BU^B_s+\pi_OU^O_s$.

The second identity is the same linear expression after substitution.

The following are unchanged:
- every passenger balance, admissible-window and shared seat-capacity row;
- every fare and penalty coefficient;
- every aircraft-side and first-stage variable and row.

### 4.1 Coupling audit

In F2, the passenger variables of scenario $s$ appear in exactly these places:

| Variables | Rows | Objective |
|---|---|---|
| $y^B_{rdks}$ | BookedBalance$(r,d,s)$ and SeatCapacity$(d,k,s)$ | coefficient $p_s\phi_d$ |
| $y^O_{rdks}$ | OndemandBalance$(r,d,s)$ and SeatCapacity$(d,k,s)$ | coefficient $p_s\phi_d$ |
| $\eta^B_{rds}$ | BookedBalance$(r,d,s)$ and UnservedBookedTotalDef$(s)$ | none (the penalty is on $U^B_s$) |
| $\eta^O_{rds}$ | OndemandBalance$(r,d,s)$ and UnservedOndemandTotalDef$(s)$ | none (the penalty is on $U^O_s$) |

With `tight_bounds`, simple upper bounds $y\le q$ and $\eta\le q$ are added.
They are implied by the balance rows.

The passenger variables appear in no other row. In particular:
- they are not in any CVaR row ($L_s$ uses only $U^B_s$, $U^O_s$);
- they are not in any first-stage row (booking protection uses its own
  variables $q_{rdk}$);
- they are not in any row of another scenario.

The audit was done on the code: the only rows that contain the variables are
built in `add_constraints_and_objective` under the names listed.

### 4.2 The conditional allocation problem

Fix every variable except the passenger block of one scenario $s$. In
particular this fixes:
- the integral $f_{dks}$;
- the integral totals $\bar U^B_s$, $\bar U^O_s$;
- $\zeta$ and $\rho_s$.

The passenger block must lie in

$$
Q_s=\Big\{(y,\eta)\ge0:\ 
\sum_{k\in W_r}y^c_{rdk}+\eta^c_{rd}=q^c_{rd}\ \forall c,r,d;\ \
\sum_{c,r:k\in W_r}y^c_{rdk}\le m f_{dks}\ \forall d,k;\ \
\sum_{r,d}\eta^c_{rd}=\bar U^c_s\ \forall c\in\{B,O\}\Big\}.
$$

Its contribution to the objective is $p_s\sum\phi_d y$, plus a constant: the
penalties are fixed by $\bar U$.

**Network interpretation.** The allocation is a flow on the network below.

| Element | Role |
|---|---|
| Request node $(c,r,d)$ | supply $q^c_{rd}$ |
| Arc $(c,r,d)\to(d,k)$, $k\in W_r$ | flow $y^c_{rdk}$, profit $\phi_d$ |
| Arc $(c,r,d)\to u_c$ | flow $\eta^c_{rd}$ |
| Arc $(d,k)\to$ sink | capacity $mf_{dks}$ |
| Arc $u_c\to$ sink | lower and upper bound $\bar U^c_s$ |

### 4.3 Proposition 6 (integrality of the conditional problem)

**Statement.** Suppose $q$, $m f_{\cdot\cdot s}$ and $\bar U_s$ are integers and
$Q_s\neq\emptyset$. Then $\max\{\sum\phi_dy:(y,\eta)\in Q_s\}$ is attained at
an integral point. Every basic optimal solution is integral.

**Proof.**
1. Write $Q_s=\{z\ge0: Az=a,\ Bz\le b\}$. Each column of $[A;B]$ has exactly
   two nonzeros, both equal to $+1$.
   - A column $y^c_{rdk}$ has one in its balance row and one in the seat row of
     $(d,k)$.
   - A column $\eta^c_{rd}$ has one in its balance row and one in the
     class-total row of $c$.
2. Partition the rows into $R_1$, the balance rows, and $R_2$, the seat rows
   together with the two class-total rows. Every column then has exactly one
   $+1$ in $R_1$ and exactly one in $R_2$.
3. So the matrix is the incidence matrix of a bipartite graph, and it is
   totally unimodular (Heller–Tompkins criterion).
4. Appending identity rows for upper bounds or slacks keeps total
   unimodularity.
5. With integral right-hand sides, every vertex of $Q_s$ is integral
   (Hoffman–Kruskal).
6. $Q_s$ is a polytope: $0\le y,\eta\le q$. So a linear objective attains its
   maximum at a vertex. ∎

### 4.4 Interaction with CVaR, and why the totals must be integral

The CVaR rows are $\rho_s\ge\omega_BU^B_s+\omega_OU^O_s-\zeta$. They involve the
passenger block only through $U_s$. Holding $U_s$ fixed therefore leaves every
CVaR row, $L_s$, $\zeta$ and $\rho$ untouched, whatever passenger allocation
inside $Q_s$ is chosen.

If instead all of $y,\eta$ were continuous **and no integer total were kept**,
the conditional problem would contain the side row
$\rho_s\ge\omega_B\sum\eta^B+\omega_O\sum\eta^O-\zeta$, with a fractional
$\zeta$ and a weighted mix of the two classes ($\omega_B\ne\omega_O$). Adding
such a row destroys the bipartite structure. The LP optimum can then be
fractional: for example, it can trade half a booked passenger against one
on-demand passenger to sit exactly at the VaR threshold.

The two integer totals restore the structure. They split the problem into:
- an integer choice of how many passengers of each class are left unserved;
- an integral transportation problem given those counts.

One total per distinct loss weight is needed. With two weights, two totals per
scenario suffice.

### 4.5 Proposition 7 (exactness of F2)

**Statement.** $z(\text{F2})=z(\text{F1})=z(\text{F0})$. Any optimal F2
solution can be turned, scenario by scenario, into an optimal F0 solution with:
- the same first stage;
- the same flights;
- the same unserved totals;
- the same service losses, VaR and CVaR.

**Proof.**

*($\le$ direction.)* Let $\sigma$ be feasible for F1. Setting
$U^c_s=\sum\eta^c$ gives a point feasible for F2 with the same objective, since
the penalty and loss are rewritten identically. So $z(\text{F2})\ge z(\text{F1})$.

*($\ge$ direction.)* Let $\sigma$ be feasible for F2. By integrality of
$U^c_s$, the values $\bar U^c_s$ are integers. For each $s$, the current
passenger block lies in $Q_s$, which is therefore nonempty. By Proposition 6,
pick an integral maximizer $(\hat y,\hat\eta)\in Q_s$. Replacing the block by it:
1. keeps every row of §4.1 satisfied;
2. keeps $U_s$, hence $L_s$, $\rho_s$, $\zeta$ and the CVaR term, unchanged;
3. changes the objective by $p_s\sum\phi_d(\hat y-y)\ge0$.

After all scenarios are processed, the result is F1-feasible with all passenger
variables integral. Proposition 3 and the recoveries of Propositions 1–2 make
the remaining variables integral without lowering the objective. Hence
$z(\text{F1})\ge z(\text{F2})$.

Neither direction touches the first stage. So the set of first-stage policies
attaining the optimum, and the optimal recourse value of every fixed first
stage, are the same in F0, F1 and F2. ∎

### 4.6 Recovery procedure

`passenger_recovery.recover_passengers`, run per scenario:
1. Read the integral $f$ and $\bar U$.
2. Build $Q_s$, with objective $\max\sum\phi_d y$.
3. Solve it with the HiGHS primal/dual simplex, which returns a basic, hence
   integral, optimum.
4. Check integrality to $10^{-6}$ and stop with an error if it fails. Nothing is
   ever rounded independently.
5. Write the integral flows back.

The report records, per scenario:
- the number of fractional values before recovery;
- the revenue change, which is $\ge0$;
- that the totals are preserved.

The recovered solution is then loaded into the **original** F0 model. There,
every row, bound and integrality requirement is checked and the objective
recomputed (`ci_lib.verify_against_original`).

**Recovery cost.** Each scenario is a small LP of about 2,770 passenger columns
on T3 (27,694 over ten scenarios). The recovery takes under 1 s for all ten
scenarios together.

### 4.7 Counts

On the T3 instance (ten scenarios):

| | F0 | F1 | F2 |
|---|---:|---:|---:|
| Passenger integer variables ($y^B,y^O,\eta^B,\eta^O$) | 27,694 | 27,694 | 0 |
| Class totals $U^B,U^O$ | – | – | 20 |
| All integer variables | 45,034 | 34,384 | 6,710 |
| Variables / rows | 209,433 / 32,462 | 209,433 / 32,462 | 209,453 / 32,482 |

The 6,710 integer variables of F2 are:

| Block | Integer variables |
|---|---:|
| $f$ | 5,040 |
| $w$ | 1,089 |
| $n$ | 504 |
| $b$ | 56 |
| $U$ | 20 |
| $x_0$ | 1 |

Without its scenario part, the integer dimension grows by
$|S|\cdot(|\mathcal D||T|+|H_s||T|+2)$ per scenario, instead of
$|S|\cdot(\text{number of passenger arcs}+\dots)$.

### 4.8 Limitations

The reformulation stays exact as long as both of the following hold:
- passenger variables of one scenario appear only in the balance, seat and
  class-total rows;
- the loss is a combination of per-class totals.

It stays exact even if fares or penalties depend on $(c,r,d,k)$. Total
unimodularity does not depend on the objective. A penalty that depends on
$(r,d)$ only requires the penalty to stay on the individual $\eta$, which is
what the identity substitution permits.

It is **no longer** exact if any of the following is added:
1. **More rows over passenger variables.** For example, class-specific seat
   quotas per flight, or destination-level service guarantees. Each puts a
   second $R_2$ entry in some columns.
2. **Request- or destination-dependent loss weights.** Then one integer total
   per distinct weight is needed. With weights per $(r,d)$, this falls back to
   F1.
3. **Non-integer seat capacities or demands.**
4. **Multi-leg itineraries**, where a passenger uses two flights.

## 5. Stage 4: valid bounds and release inequalities (F3)

These are switched on by `tight_bounds` and `release_inequalities`.

**Valid bounds.** These hold for every feasible point; the proofs are in the
docstring of `_apply_tight_bounds`.
- $w_{hts}\le\min\big(F,\sum_{g:h_g=h,t\in\Theta_g}N_g\big)$. This follows from
  GroupSize and DurationStartTotal, together with
  occupancy $\le b+b^+\le F$.
- $f_{dks},v^+_{dks},v^-_{dks}\le J$. This uses $v^+=f-n+v^-\le f$, because
  $v^-\le n$.
- $y\le q$, $\eta\le q$, and $U^c_s\le\sum q^c$.

**Objective-preserving bound.** The bound $0\le\zeta\le L_{\max}$ is not valid
for every feasible point. It is valid because the Rockafellar–Uryasev function
$\zeta\mapsto\zeta+\frac{1}{1-\alpha}E(L-\zeta)^+$ is nonincreasing below
$\min L\ge0$ and nondecreasing above $\max L\le L_{\max}$.

**What is deliberately not bounded.** No bound on $f$ is derived from demand.
Commitment and cancellation costs can make flights with empty seats optimal.

**Release inequalities.** The rows

$$
\sum_{k\le t}w_{hks}\le\sum_{g:h_g=h,\ a_g\le t}N_g
$$

are implied by GroupSize and DurationStartTotal: every start at $k\le t$
belongs to a group with $a_g\le k$. They are added only as explicit cuts.

Their computational effect is reported in the ablation (E4).

## 6. Stage 3: consensus warm start (a primal heuristic)

This section belongs to category 3, **primal heuristics**. It neither
reformulates nor approximates the target problem. Its only output is one
feasible point of the unchanged 10-scenario model, given to HiGHS as a MIP
start. Optimality and the gap are certified by HiGHS's own dual bound on the
full model.

Steps, implemented in `src/warm_start.py`:

1. **Wait-and-see policies.** For every target scenario $s$, the one-scenario
   problem (probability 1, first stage free) is solved in its own process
   (1 thread, 300 s, 1% gap). The result is a first stage
   $(x_0^s,n^s,b^s)$.
2. **Consensus.** The element-wise probability-weighted mean, using the target
   $p_s$ and rounded to the nearest integer:
   $\tilde n_{dt}=\mathrm{round}\big(\sum_s p_s n^s_{dt}\big)$, and likewise
   for $b_t$ and $x_0$. A weighted median is also available.
3. **Repair.** The consensus can violate the first-stage rows: rounding can
   exceed the planned take-off capacity, or leave booked demand without enough
   protected seats. A small first-stage-only MIP restores feasibility:
   $\min\sum|n-\tilde n|$ subject to PlannedDepartureCapacity,
   BookingProtectionBalance and ProtectedSeatCapacity, with $x_0$ and $b$
   fixed. It also computes a consistent booking protection $q$.
4. **Recourse.** With $(x_0,n,b)$ fixed, each scenario's recourse
   $\max\ \Pi_s-\theta L_s$ is solved separately, in parallel (1 thread,
   120 s, 0.2% gap). Once the first stage is fixed, the scenarios share only
   $\zeta$.
5. **Assembly.** The scenario solutions are combined. $\zeta$ is set to the
   empirical $\alpha$-quantile of the realized losses under the target
   probabilities, and $\rho_s=(L_s-\zeta)^+$. This is the Rockafellar–Uryasev
   minimizer for the fixed losses.
6. **Audit and hand-over.** Every bound, integrality condition and row of the
   target model is checked (`audit_start`). The full column vector is then
   passed through `Highs.setSolution`. The log must report "MIP start solution
   is feasible", and every first-stage variable stays free in the final solve.

**Why it is not an approximation.** The consensus and the per-scenario solves
only choose a candidate point. No scenario, probability or constraint of the
target is changed. A poor candidate would simply give a weaker start, and HiGHS
would still certify against the full model's bound.

Step 4 uses the risk-penalized single-scenario objective
$\Pi_s-\theta L_s$. It is a heuristic choice and need not maximize the
assembled CVaR objective; this affects only the quality of the start.

## 7. Numerical validation

`stage_validation.py` runs twelve pilot instances (12 periods, 3 destinations, 3
scenarios). Each is solved to proven optimality (mip_rel_gap = 0) under F0, F1,
F2 and F3.

The instances cover:
- both passenger classes and nonuniform fares;
- class-specific penalties;
- overlapping service windows ($\ell=2$);
- scarce aircraft, chargers and take-offs;
- nonzero unserved passengers and binding seat capacity;
- a risk-neutral objective ($\theta=0$);
- $\alpha\in\{0.8,0.9,0.95\}$ and $\theta\in\{0,22,50\}$.

Two checks are made per case:
1. Independent optima: is $z(F_i)$ equal to $z(F0)$?
2. Fixed-policy recourse: F0's optimal first stage is fixed in every formulation
   and re-solved.

Every F1–F3 optimum is also recovered and loaded into F0. The results are in
`exactness_validation.csv` and summarized in the final report.
