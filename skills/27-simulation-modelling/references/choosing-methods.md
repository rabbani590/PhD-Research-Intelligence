# Choosing a model and a method

| Question is about | Start with | Move up when |
|---|---|---|
| A quantity in balance | Algebra, `kind: formula` | it changes in time |
| Change over time, well mixed | Ordinary differential equations, `kind: ode` | place matters |
| Steps, generations, queues | Difference equations, `kind: map`; discrete-event tools | individuals differ |
| Individuals who interact | Agent-based model (Mesa, NetLogo) | |
| Stress, heat, fields in a solid | Finite elements (COMSOL, ANSYS, FEniCS) | |
| Flow | Hand calculation, then finite volumes (OpenFOAM, Fluent) | turbulence or phases change the answer |
| Atoms and molecules | Molecular dynamics, density functional theory | |

## Solvers for differential equations

| Situation | Method |
|---|---|
| Smooth, similar speeds | RK45 or DOP853 |
| Fast and slow parts together (stiff) | Radau, BDF or LSODA |
| Energy must be kept over long times | A symplectic method, outside this plugin |

If an explicit method needs tiny steps, suspect stiffness. If results change when the tolerance is tightened, the first results were wrong.

## Meshes

Use at least three meshes with a refinement ratio above 1.3. Follow the quantity you will report, and not only a residual. The observed order should be near the order of the scheme. If it is not, the meshes are too coarse or something else dominates.

## Sensitivity

Changing one factor at a time misses interactions. Use Morris to drop inputs that do nothing, then Sobol for the rest. The interval of an index has to be small compared with the index: raise the samples if not.

## Software that this plugin does not run

For COMSOL, ANSYS, Simulink and OpenFOAM, record: version, physics or solver, element type and order, mesh counts and quality, conditions, material data with source, time step, convergence limits, and the file name with its fingerprint.
