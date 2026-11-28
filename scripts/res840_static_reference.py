"""Independent verifier for the protected RES-840 static equilibrium witness."""
import hashlib
import math
import mujoco
import numpy as np

from biosyngen_benchmark.paired_source import require
from biosyngen_benchmark.spatial_oracle import contact_admissibility, static_balance, support_polygon
from biosyngen.spatial.model_v2 import HumanV2Spec, build_mjcf_v2
from biosyngen.spatial.plant_v2 import HumanV2Plant
from biosyngen.spatial.grasp_diagnostics import PADS
from biosyngen.spatial.receiving_grasp_v2 import CONTACT_MARGIN_M, MAX_PENETRATION_M, SOLES, self_intersections
from biosyngen.spatial.grasp_mechanics import candidate_contacts
from scripts.res840_observation_contract import STATIC_CERTIFIED


def _plant(world, witness):
    require(isinstance(world, dict), "STATIC_WORLD_SPEC_MISSING")
    plant_spec = HumanV2Spec()
    xml = build_mjcf_v2(plant_spec)
    require(hashlib.sha256(xml.encode()).hexdigest() == world.get("mjcf_sha256"), "STATIC_WORLD_HASH_MISMATCH")
    plant = HumanV2Plant.build(plant_spec)
    d, m = plant.data, plant.model
    qpos = witness.get("qpos") if isinstance(witness, dict) else None
    require(isinstance(qpos, list) and len(qpos) == m.nq and np.isfinite(qpos).all(), "STATIC_QPOS_INVALID")
    d.qpos[:] = qpos
    d.qvel[:] = 0
    mujoco.mj_forward(m, d)
    return plant


def static_reference(manifest, reference):
    """Rebuild V2 and qualify the stored force allocation without optimization."""
    world = manifest.get("world") if isinstance(manifest, dict) else None
    witness = reference.get("static_witness") if isinstance(reference, dict) else None
    require(isinstance(witness, dict), "STATIC_WITNESS_MISSING")
    plant = _plant(world, witness)
    m, d = plant.model, plant.data
    shaft = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "bar_shaft")
    floor = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "floor")
    pads = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, f"{s}_{p}") for s in "lr" for p in PADS]
    soles = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, f"{s}_{p}_sole") for s in "lr" for p in SOLES]
    detected = candidate_contacts(m, d, pads + soles + [shaft, floor], CONTACT_MARGIN_M)
    rows = [c for c in detected if ({c["geom1"], c["geom2"]} & {shaft} and {c["geom1"], c["geom2"]} & set(pads))
            or ({c["geom1"], c["geom2"]} & {floor} and {c["geom1"], c["geom2"]} & set(soles))]
    admitted = {id(c) for c in rows}
    require(not any(c["dist"] < 0 and id(c) not in admitted for c in detected)
            and all(c["dist"] >= -MAX_PENETRATION_M for c in rows)
            and not self_intersections(plant)["penetrating"], "STATIC_POSE_INTERSECTION_REFUSED")
    for joint in range(m.njnt):
        if m.jnt_type[joint] == mujoco.mjtJoint.mjJNT_HINGE:
            lo, hi = m.jnt_range[joint]
            angle = d.qpos[m.jnt_qposadr[joint]]
            require(min(angle - lo, hi - angle) >= 1e-9, "STATIC_POSE_JOINT_LIMIT_REFUSED")
    expected = witness.get("contact_forces")
    require(isinstance(expected, list) and len(expected) == len(rows) > 0, "STATIC_CONTACT_INVENTORY_MISMATCH")
    unmatched = list(expected)
    require(all(isinstance(x, dict) for x in unmatched), "STATIC_CONTACT_WITNESS_INVALID")
    ordered = []
    for c in rows:
        a, b = (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g) for g in (c["geom1"], c["geom2"]))
        matches = [x for x in unmatched if (x.get("geom1"), x.get("geom2")) == (a, b)
                   and np.allclose(x.get("point"), c["point"], rtol=0, atol=1e-10)]
        require(len(matches) == 1, "STATIC_CONTACT_IDENTITY_MISMATCH")
        x = matches[0]
        unmatched.remove(x)
        f = np.asarray(x.get("force_on_body2"), dtype=float)
        require(f.shape == (3,) and np.isfinite(f).all(), "STATIC_CONTACT_FORCE_INVALID")
        require(abs(float(x.get("dist")) - c["dist"]) <= 1e-10, "STATIC_CONTACT_GEOMETRY_MISMATCH")
        ordered.append((c, f))
    require(not unmatched, "STATIC_CONTACT_INVENTORY_MISMATCH")

    # Project stored world forces through independently recomputed point Jacobians.
    mujoco.mj_forward(m, d)
    generalized = np.zeros(m.nv)
    for c, force in ordered:
        jp1 = np.zeros((3, m.nv)); jr1 = np.zeros((3, m.nv))
        jp2 = np.zeros((3, m.nv)); jr2 = np.zeros((3, m.nv))
        mujoco.mj_jac(m, d, jp1, jr1, c["point"], c["body1"])
        mujoco.mj_jac(m, d, jp2, jr2, c["point"], c["body2"])
        generalized += (jp2-jp1).T @ force
        fn = float(force @ c["normal"])
        ft = np.linalg.norm(force - fn*c["normal"])
        require(fn >= -1e-9 and ft <= c["mu"]*max(fn, 0)*(1+1e-6)+1e-9, "STATIC_CONTACT_FRICTION_INVALID")
    actuator = witness.get("actuator_force")
    require(isinstance(actuator, dict), "STATIC_ACTUATOR_WITNESS_INVALID")
    actuator_names = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, a) for a in range(m.nu)]
    require(set(actuator) == set(actuator_names), "STATIC_ACTUATOR_INVENTORY_MISMATCH")
    for a, name in enumerate(actuator_names):
        force = float(actuator[name]); j = int(m.actuator_trnid[a, 0])
        require(math.isfinite(force) and m.actuator_forcerange[a, 0]-1e-9 <= force <= m.actuator_forcerange[a, 1]+1e-9,
                "STATIC_ACTUATOR_CAPACITY_EXCEEDED")
        generalized[int(m.jnt_dofadr[j])] += float(m.actuator_gear[a, 0])*force
    equality = np.asarray(witness.get("equality_force"), dtype=float)
    eq_rows = [i for i in range(d.nefc) if d.efc_type[i] == mujoco.mjtConstraint.mjCNSTR_EQUALITY]
    require(equality.shape == (len(eq_rows),) and np.isfinite(equality).all(), "STATIC_EQUALITY_WITNESS_INVALID")
    if mujoco.mj_isSparse(m):
        jac = np.zeros((d.nefc, m.nv))
        mujoco.mju_sparse2dense(jac, d.efc_J, d.efc_J_rownnz, d.efc_J_rowadr, d.efc_J_colind)
    else:
        jac = d.efc_J[:d.nefc*m.nv].reshape(d.nefc, m.nv)
    if eq_rows:
        generalized += jac[eq_rows].T @ equality
    residual = generalized - (d.qfrc_bias-d.qfrc_passive)
    tol = 1e-6*max(1., float(np.abs(d.qfrc_bias-d.qfrc_passive).max()))
    require(np.isfinite(residual).all() and np.abs(residual).max(initial=0) <= tol, "STATIC_GENERALIZED_BALANCE_FAILED")

    # Independent body-level wrench checks, using only rebuilt masses/COM and witness contacts.
    body_names = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, i) for i in range(m.nbody)]
    oracle_contacts = []
    for c, f in ordered:
        g1, g2 = (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g) for g in (c["geom1"], c["geom2"]))
        oracle_contacts.append(dict(geom1=g1, geom2=g2, body1=body_names[c["body1"]] or "world",
            body2=body_names[c["body2"]] or "world", point=c["point"].tolist(), normal=c["normal"].tolist(),
            force_on_body2=f.tolist(), friction=c["mu"]))
    frame = dict(bodies=[dict(name=body_names[b], mass=float(m.body_mass[b]), com=d.xipos[b].tolist())
                         for b in range(1, m.nbody)], contacts=oracle_contacts, grips=[], gravity=m.opt.gravity.tolist())
    frames = reference.get("frames")
    require(isinstance(frames, list) and frames and isinstance(frames[0], dict), "STATIC_START_FRAME_MISSING")
    declared = frames[0]
    require(declared.get("t") == 0, "STATIC_START_TIME_INVALID")
    require(np.allclose(declared.get("gravity"), m.opt.gravity, rtol=0, atol=1e-12), "STATIC_START_GRAVITY_MISMATCH")
    expected_bodies = declared.get("bodies")
    require(isinstance(expected_bodies, list) and len(expected_bodies) == len(frame["bodies"]), "STATIC_START_BODY_INVENTORY_MISMATCH")
    actual_bodies = {b["name"]: b for b in frame["bodies"]}
    require(len(actual_bodies) == len(frame["bodies"]) and len({b.get("name") for b in expected_bodies}) == len(expected_bodies),
            "STATIC_START_BODY_NAMES_INVALID")
    for body in expected_bodies:
        current = actual_bodies.get(body.get("name"))
        require(current is not None and abs(float(body["mass"]) - current["mass"]) <= 1e-12
                and np.allclose(body["com"], current["com"], rtol=0, atol=1e-10), "STATIC_START_BODY_MISMATCH")
        velocity = np.asarray(body.get("v"), dtype=float)
        angular_velocity = np.asarray(body.get("w"), dtype=float)
        require(velocity.shape == angular_velocity.shape == (3,) and np.isfinite(velocity).all()
                and np.isfinite(angular_velocity).all() and np.linalg.norm(velocity) <= 1e-12
                and np.linalg.norm(angular_velocity) <= 1e-12, "STATIC_START_MOTION_INVALID")
    require(declared.get("external") == [] and declared.get("grips") == [], "STATIC_START_EXTERNAL_LOAD_INVALID")
    angles = plant.joint_angles()
    require(declared.get("joint_angles") == angles, "STATIC_START_JOINTS_MISMATCH")
    bar = plant.body_id("barbell")
    bar_pose = declared.get("bar_frame")
    require(isinstance(bar_pose, dict) and np.allclose(bar_pose.get("position"), d.xpos[bar], rtol=0, atol=1e-10)
            and np.allclose(bar_pose.get("rotation"), d.xmat[bar].reshape(3, 3), rtol=0, atol=1e-10),
            "STATIC_START_BAR_FRAME_MISMATCH")
    require(contact_admissibility(frame)["outcome"] == "PASS", "STATIC_ORACLE_CONTACT_REJECTED")
    require(static_balance(frame)["outcome"] == "PASS", "STATIC_ORACLE_WHOLE_BODY_REJECTED")
    bar = "barbell"
    require(static_balance(frame, members={bar})["outcome"] == "PASS", "STATIC_ORACLE_BAR_REJECTED")
    require(support_polygon(frame)["outcome"] == "PASS", "STATIC_ORACLE_SUPPORT_REJECTED")
    sides = set()
    for c in oracle_contacts:
        if "world" not in (c["body1"], c["body2"]):
            continue
        human_force = np.asarray(c["force_on_body2"]) * (1 if c["body2"] != "world" else -1)
        foot = c["body2"] if c["body1"] == "world" else c["body1"]
        if foot.startswith(("l_foot", "l_forefoot", "l_toes", "r_foot", "r_forefoot", "r_toes")) and human_force[2] > 1e-6:
            sides.add(foot[0])
    require(sides == {"l", "r"}, "STATIC_BILATERAL_SUPPORT_REQUIRED")
    return STATIC_CERTIFIED
