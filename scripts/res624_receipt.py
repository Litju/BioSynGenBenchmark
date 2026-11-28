"""RES-624 Gate H: reproducible qualification-receipt fields bound to the exact code and platform.

``full_receipt()`` records the Git HEAD, worktree cleanliness (everything outside the evidence output
directories counts), hashes of every RES-624 source and of the compiled model/parameter set, library
versions, platform/CPU, solver configuration, controller and independent-evaluator identity.
A receipt with ``worktree_clean == False`` must never be used to certify a commit.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict
import platform
import subprocess
import sys
from pathlib import Path

SOURCES = (
    "biosyngen/spatial/model_v2.py", "biosyngen/spatial/plant_v2.py", "biosyngen/spatial/anthropometry.py",
    "biosyngen/spatial/model.py", "biosyngen/spatial/plant.py", "biosyngen/spatial/feet_v2.py",
    "biosyngen/spatial/grasp_fixture.py", "biosyngen/spatial/grasp_mechanics.py", "biosyngen/spatial/grasp_diagnostics.py",
    "biosyngen/spatial/receiving_grasp_v2.py", "biosyngen/spatial/receiving_v2.py",
    "biosyngen_benchmark/receiving_acceptance.py", "biosyngen_benchmark/spatial_oracle.py", "biosyngen_benchmark/rigid_body_check.py",
    "biosyngen_benchmark/grasp_contract.py", "biosyngen_benchmark/qualification_scope.py",
    "biosyngen_benchmark/failure_signature.py", "biosyngen_benchmark/negative_signature.py",
    "scripts/res624_receiving_campaign.py", "scripts/res624_receiving_qualification.py", "scripts/res624_numerical_verification.py",
    "scripts/res624_adversarial_scenes.py", "scripts/res624_red_canary.py", "scripts/res624_anthropometric_diagnosis.py",
    "scripts/res618_fullbody_qualification.py",
    "scripts/res624_receipt.py", "scripts/res624_compare_platforms.py",
)
EVALUATOR = ("biosyngen_benchmark/receiving_acceptance.py", "biosyngen_benchmark/spatial_oracle.py",
             "biosyngen_benchmark/rigid_body_check.py", "biosyngen_benchmark/grasp_contract.py",
             "biosyngen_benchmark/qualification_scope.py", "biosyngen_benchmark/failure_signature.py",
             "biosyngen_benchmark/negative_signature.py")


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def source_identity():
    """Return the exact checkout identity and permitted Python file digests."""
    head = _git("rev-parse", "HEAD")
    entries = _git("ls-tree", "-r", "-z", head, "--", *SOURCES).split("\0")
    blobs, sha256, permitted = {}, {}, {}
    for entry in filter(None, entries):
        metadata, path = entry.split("\t", 1)
        mode, kind, oid = metadata.split()
        if mode != "100644" or kind != "blob" or path in blobs:
            raise ValueError(f"unexpected source tree entry: {path}")
        data = subprocess.check_output(["git", "cat-file", "blob", oid])
        blobs[path] = oid
        sha256[path] = hashlib.sha256(data).hexdigest()
        permitted[path] = {sha256[path]}
        if path.endswith(".py") and b"\r" not in data:
            permitted[path].add(hashlib.sha256(data.replace(b"\n", b"\r\n")).hexdigest())
    if blobs.keys() != set(SOURCES):
        raise ValueError("incomplete RES-624 source inventory in Git tree")
    return dict(head=head, tree=_git("rev-parse", f"{head}^{{tree}}"), source_git_blobs=blobs,
                source_sha256=sha256), permitted


def runtime_source_sha256(permitted):
    digests = {}
    for path, allowed in permitted.items():
        digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        if digest not in allowed:
            raise ValueError(f"runtime source differs from its Git blob: {path}")
        digests[path] = digest
    return digests


def solver_config(model):
    o = model.opt
    return dict(timestep_s=float(o.timestep), integrator=int(o.integrator), cone=int(o.cone), impratio=float(o.impratio),
                solver=int(o.solver), iterations=int(o.iterations), tolerance=float(o.tolerance), noslip_iterations=int(o.noslip_iterations),
                gravity=o.gravity.tolist())


def model_identity(plant):
    import numpy as np
    from biosyngen.spatial.model_v2 import build_mjcf_v2

    m = plant.model
    fields = ("body_mass", "body_inertia", "body_pos", "body_quat", "body_ipos", "body_iquat",
              "geom_size", "geom_pos", "geom_quat", "geom_type", "geom_bodyid", "geom_friction",
              "geom_contype", "geom_conaffinity", "geom_condim", "geom_solref", "geom_solimp",
              "geom_margin", "geom_gap", "jnt_range", "jnt_axis", "jnt_pos", "jnt_limited",
              "actuator_forcerange", "actuator_ctrlrange", "actuator_gainprm", "actuator_biasprm",
              "actuator_gear", "dof_armature", "dof_damping", "eq_data")
    h = hashlib.sha256()
    exact = hashlib.sha256()
    for field in fields:
        values = np.ascontiguousarray(getattr(m, field), dtype="<f8")
        if not np.isfinite(values).all():
            raise ValueError(f"nonfinite compiled model field: {field}")
        header = f"{field}:{values.shape}\0".encode("ascii")
        payload = values.tobytes()
        h.update(header)
        h.update(payload)
        if field != "geom_quat":
            exact.update(header)
            exact.update(payload)
    return dict(parameter_set_sha256=h.hexdigest(), exact_parameter_set_sha256=exact.hexdigest(),
                geom_quat=m.geom_quat.tolist(), nbody=int(m.nbody), ngeom=int(m.ngeom), nu=int(m.nu),
                declared_spec=asdict(plant.spec),
                declared_mjcf_sha256=hashlib.sha256(build_mjcf_v2(plant.spec).encode("utf-8")).hexdigest(),
                actuator_capacity_nm={name: capacity for name, _, capacity in plant.actuated},
                bar_mass_kg=float(m.body_mass[plant.body_id("barbell")]), human_mass_kg=float(m.body_mass[1:].sum()-m.body_mass[plant.body_id("barbell")]),
                solver=solver_config(m))


def _status_path(line):
    """Path of a porcelain status line (the leading status space may be stripped)."""
    return line[2:].strip().replace("\\", "/")


def full_receipt(plants=None, ignore_prefixes=("runs/i3/res624/",)):
    import mujoco
    import numpy as np
    import scipy

    source, permitted = source_identity()
    status = [ln for ln in _git("status", "--porcelain").splitlines()
              if not any(_status_path(ln).startswith(p) for p in ignore_prefixes)]
    r = dict(**source, branch=_git("rev-parse", "--abbrev-ref", "HEAD"),
             worktree_clean=not status, uncommitted_outside_evidence=status,
             python=sys.version.split()[0], mujoco=mujoco.__version__, scipy=scipy.__version__, numpy=np.__version__,
             platform=platform.platform(), machine=platform.machine(), processor=platform.processor(),
             evaluator=dict(identity="biosyngen_benchmark.receiving_acceptance.evaluate_receiving",
                            sha256={p: source["source_sha256"][p] for p in EVALUATOR}),
             controller=dict(identity="biosyngen.spatial.receiving_grasp_v2.EquilibriumHoldController"),
             runtime_source_sha256=runtime_source_sha256(permitted))
    from biosyngen.spatial.receiving_grasp_v2 import EquilibriumHoldController as C
    r["controller"].update(com_kp=C.COM_KP, com_kd=C.COM_KD, grip_fraction=.6)
    if plants:
        r["models"] = {k: model_identity(p) for k, p in plants.items()}
    return r
