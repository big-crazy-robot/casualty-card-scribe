# The exercise in short

A take-home exercise for an AI Engineer role, with a 3–4 hour budget. The full brief belongs to the
studio that set it and is not published here; this is a summary in our own words.

- **Input:** 50 recorded casualty handovers (synthetic voices; clean to very noisy, some over a radio
  link, some with two speakers), the blank fillable TCCC card, the ground-truth values per recording,
  the same truth filled into PDFs, and a map from ground-truth keys to PDF fields.
- **Goal:** a working prototype that turns a recorded handover into a filled TCCC card. A blank field
  means the handover never said it; a missed or invented detail is the dangerous error.
- **Left to the candidate:** how speech becomes text, how much of an agent it needs, what to do with
  unclear or self-contradicting handovers, the MVP scope and the stack.
- **Out of scope:** authentication, deployment, on-device running, production-grade error handling.
- **Deliverables:** a small repo that runs, the filled cards, an accuracy % against the ground truth with
  how it is calculated, and a short README on the thinking, the decisions and what comes next.
- **Terms:** MIST is the usual order of a handover (Mechanism, Injuries, Signs, Treatment); the battle
  roster number is first-name initial, surname initial and the "last four" of the service number; evac
  category is urgent / priority / routine, with "Cat A" and "T1" meaning urgent.
