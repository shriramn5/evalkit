/**
 * ExpectedTrajectory — drag-reorderable list of expected tool-call steps.
 *
 * Each step: { name, status: required|forbidden|optional|not_necessary, order, args_constraint }.
 *
 * Props:
 *   value:    list of steps (controlled)
 *   onChange: (newSteps) => void
 *
 * `order` is renumbered on every onChange so it always matches the array index + 1.
 * (Server allows gaps, but we don't introduce them client-side.)
 *
 * Status pill cycles: required → forbidden → optional → not_necessary → required.
 */

import { useMemo } from "react";
import {
  DndContext,
  PointerSensor,
  KeyboardSensor,
  useSensor,
  useSensors,
  closestCenter,
} from "@dnd-kit/core";
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";

const STATUS_CYCLE = ["required", "forbidden", "optional", "not_necessary"];
const STATUS_COLORS = {
  required:      { bg: "var(--ok-bg)",   fg: "var(--ok-fg)" },
  forbidden:     { bg: "var(--err-bg)",  fg: "var(--err-fg)" },
  optional:      { bg: "var(--warn-bg)", fg: "var(--warn-fg)" },
  not_necessary: { bg: "#eee",           fg: "#555" },
};

function nextStatus(s) {
  const i = STATUS_CYCLE.indexOf(s);
  return STATUS_CYCLE[(i + 1) % STATUS_CYCLE.length];
}

function renumber(steps) {
  return steps.map((s, i) => ({ ...s, order: i + 1 }));
}

function StepRow({ step, index, onPatch, onDelete }) {
  const id = `step-${index}`;
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id });

  const colors = STATUS_COLORS[step.status] || STATUS_COLORS.required;

  return (
    <div
      ref={setNodeRef}
      style={{
        transform: CSS.Transform.toString(transform),
        transition,
        opacity: isDragging ? 0.5 : 1,
        display: "flex",
        gap: 6,
        alignItems: "center",
        padding: "4px 6px",
        marginBottom: 4,
        background: "var(--row-bg, #fafafa)",
        border: "1px solid #ddd",
        borderRadius: 4,
        fontSize: 13,
      }}
    >
      <span
        {...attributes}
        {...listeners}
        title="Drag to reorder"
        style={{
          cursor: "grab",
          padding: "0 4px",
          color: "#888",
          userSelect: "none",
        }}
      >
        ⋮⋮
      </span>
      <span style={{ minWidth: 24, color: "#888" }}>{step.order}.</span>
      <input
        type="text"
        value={step.name}
        placeholder="tool_name"
        onChange={(e) => onPatch({ name: e.target.value })}
        style={{ flex: 1, fontFamily: "monospace", fontSize: 12 }}
      />
      <button
        type="button"
        onClick={() => onPatch({ status: nextStatus(step.status) })}
        title="Click to cycle: required → forbidden → optional → not_necessary"
        style={{
          padding: "2px 8px",
          fontSize: 11,
          fontWeight: 600,
          background: colors.bg,
          color: colors.fg,
          border: "1px solid #ccc",
          borderRadius: 3,
          cursor: "pointer",
        }}
      >
        {step.status}
      </button>
      <button
        type="button"
        onClick={onDelete}
        title="Delete step"
        style={{
          padding: "2px 6px",
          fontSize: 12,
          background: "transparent",
          border: "none",
          color: "#c33",
          cursor: "pointer",
        }}
      >
        ×
      </button>
    </div>
  );
}

export default function ExpectedTrajectory({ value, onChange }) {
  const steps = value || [];
  const ids = useMemo(() => steps.map((_, i) => `step-${i}`), [steps]);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const handleDragEnd = (e) => {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const from = ids.indexOf(active.id);
    const to = ids.indexOf(over.id);
    onChange(renumber(arrayMove(steps, from, to)));
  };

  const patchAt = (i, patch) => {
    const next = steps.map((s, idx) => (idx === i ? { ...s, ...patch } : s));
    onChange(renumber(next));
  };
  const deleteAt = (i) => {
    onChange(renumber(steps.filter((_, idx) => idx !== i)));
  };
  const addStep = () => {
    onChange(
      renumber([
        ...steps,
        { name: "", status: "required", order: steps.length + 1, args_constraint: null },
      ]),
    );
  };

  return (
    <div>
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
        <SortableContext items={ids} strategy={verticalListSortingStrategy}>
          {steps.map((step, i) => (
            <StepRow
              key={ids[i]}
              step={step}
              index={i}
              onPatch={(patch) => patchAt(i, patch)}
              onDelete={() => deleteAt(i)}
            />
          ))}
        </SortableContext>
      </DndContext>
      <button
        type="button"
        className="btn secondary"
        onClick={addStep}
        style={{ fontSize: 12, padding: "2px 8px" }}
      >
        + Add step
      </button>
      {steps.length === 0 && (
        <div className="hint" style={{ fontSize: 12, marginTop: 4 }}>
          No expected steps yet — run LLM Judge to pre-fill, or add steps manually.
        </div>
      )}
    </div>
  );
}
