import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { api, errorMessage, HostQueue, HostTicket } from "../api";
import type { HostOutletContext } from "./HostLayout";

function weekdayLabel(): string {
  return new Intl.DateTimeFormat("es", { weekday: "long" }).format(new Date());
}

function SortableRow({
  ticket,
  onCall,
}: {
  ticket: HostTicket;
  onCall: (ticket: HostTicket) => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: ticket.id,
  });
  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.88 : 1,
  };

  return (
    <div ref={setNodeRef} style={style} className="host-row">
      <button type="button" className="drag-handle" aria-label="Reordenar" {...attributes} {...listeners}>
        ⋮⋮
      </button>
      <span className="row-pos">{ticket.position ?? "—"}</span>
      <div>
        <div className="row-name">{ticket.display_name}</div>
        <div className="row-meta">
          {ticket.party_size} pers. · {ticket.phone_e164}
        </div>
      </div>
      <button type="button" className="btn-call" onClick={() => onCall(ticket)}>
        Llamar
      </button>
    </div>
  );
}

function StaticRow({ ticket }: { ticket: HostTicket }) {
  return (
    <div className="host-row host-row--static">
      <span className="row-pos">{ticket.position ?? "—"}</span>
      <div>
        <div className="row-name">{ticket.display_name}</div>
        <div className="row-meta">
          {ticket.party_size} pers. · {ticket.phone_e164}
        </div>
      </div>
    </div>
  );
}

export default function HostQueuePage() {
  const { restaurantName } = useOutletContext<HostOutletContext>();
  const [queue, setQueue] = useState<HostQueue | null>(null);
  const [waiting, setWaiting] = useState<HostTicket[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [pendingCall, setPendingCall] = useState<HostTicket | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 120, tolerance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const load = useCallback(async () => {
    try {
      const data = await api.queue();
      setQueue(data);
      setWaiting(data.waiting);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
    const id = window.setInterval(() => void load(), 20_000);
    return () => window.clearInterval(id);
  }, [load]);

  async function persistOrder(nextWaiting: HostTicket[]) {
    setWaiting(nextWaiting);
    try {
      await api.reorder(nextWaiting.map((item) => item.id));
      await load();
    } catch (err) {
      setError(errorMessage(err));
      await load();
    }
  }

  function onDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = waiting.findIndex((item) => item.id === active.id);
    const newIndex = waiting.findIndex((item) => item.id === over.id);
    if (oldIndex < 0 || newIndex < 0) return;
    void persistOrder(arrayMove(waiting, oldIndex, newIndex));
  }

  async function confirmCall() {
    if (!pendingCall) return;
    try {
      await api.call(pendingCall.id);
      setPendingCall(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const inQueueCount = queue ? queue.waiting.length + queue.called.length : 0;

  return (
    <>
      <div className="host-queue-header">
        <h2>
          {restaurantName} · {weekdayLabel()}
        </h2>
        {queue ? (
          <span className="host-queue-meta">{inQueueCount} en cola</span>
        ) : null}
      </div>

      {error ? <p className="error">{error}</p> : null}

      {queue && queue.called.length > 0 ? (
        <section className="section">
          <h3>Llamados (esperando confirmación)</h3>
          <div className="host-list">
            {queue.called.map((ticket) => (
              <StaticRow key={ticket.id} ticket={ticket} />
            ))}
          </div>
        </section>
      ) : null}

      <section className="section">
        <h3>En espera</h3>
        {waiting.length === 0 ? (
          <p className="muted">Nadie en espera.</p>
        ) : (
          <div className="host-list">
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
              <SortableContext items={waiting.map((item) => item.id)} strategy={verticalListSortingStrategy}>
                {waiting.map((ticket) => (
                  <SortableRow key={ticket.id} ticket={ticket} onCall={setPendingCall} />
                ))}
              </SortableContext>
            </DndContext>
          </div>
        )}
      </section>

      {queue && queue.on_the_way.length > 0 ? (
        <section className="section">
          <h3>Confirmaron «Voy en camino»</h3>
          <div className="host-list">
            {queue.on_the_way.map((ticket) => (
              <StaticRow key={ticket.id} ticket={ticket} />
            ))}
          </div>
        </section>
      ) : null}

      {pendingCall ? (
        <div className="modal-backdrop" role="presentation" onClick={() => setPendingCall(null)}>
          <div className="modal card" role="dialog" onClick={(event) => event.stopPropagation()}>
            <h3>¿Llamar a {pendingCall.display_name}?</h3>
            <p className="muted">
              {pendingCall.party_size} personas · {pendingCall.phone_e164}
            </p>
            <div className="actions">
              <button type="button" className="btn-block" onClick={() => void confirmCall()}>
                Confirmar llamada
              </button>
              <button type="button" className="secondary btn-block" onClick={() => setPendingCall(null)}>
                Cancelar
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
