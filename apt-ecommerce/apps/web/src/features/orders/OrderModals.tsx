"use client";

import { useState, type ReactNode } from "react";
import { ArrowRight, RotateCcw, Send, Star, X } from "lucide-react";
import type { ReplacementDraft, StoreOrder } from "@aeroparthub/types";
import { PageButton } from "@/components/common/ui";

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="za-modal-backdrop" onMouseDown={(event) => { if (event.currentTarget === event.target) onClose(); }}>
      <section className="za-modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div className="za-modal-head">
          <div><div className="za-eyebrow">AeroPartHub orders</div><h2 id="modal-title">{title}</h2></div>
          <button className="za-icon-button" onClick={onClose} aria-label="Close dialog"><X size={17} /></button>
        </div>
        {children}
      </section>
    </div>
  );
}

export function ReviewModal({ productName, onClose, onSubmit }: { productName: string; onClose: () => void; onSubmit: (rating: number, comment: string) => void }) {
  const [rating, setRating] = useState(5);
  const [text, setText] = useState("");
  return (
    <Modal title="Rate and review this product" onClose={onClose}>
      <form className="za-form-grid za-order-review-form" onSubmit={(event) => { event.preventDefault(); onSubmit(rating, text.trim()); }}>
        <div className="za-review-product-summary">
          <span className="za-review-product-icon"><Star size={16} /></span>
          <span><strong>{productName}</strong><small>Verified purchase · delivered order</small></span>
        </div>
        <div className="za-field full">
          <label id="order-review-rating-label">Your rating</label>
          <div className="za-review-rating-picker" role="radiogroup" aria-labelledby="order-review-rating-label">
            {[1, 2, 3, 4, 5].map((n) => (
              <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={`${n} star rating`} className={n <= rating ? "selected" : ""} onClick={() => setRating(n)}>
                <Star size={21} fill={n <= rating ? "currentColor" : "none"} />
              </button>
            ))}
            <span>{rating} out of 5</span>
          </div>
        </div>
        <div className="za-field full">
          <label htmlFor="order-review-text">Your review</label>
          <textarea id="order-review-text" required minLength={10} maxLength={800} value={text} onChange={(e) => setText(e.target.value)} placeholder="What did you like about this product? How did it work in your build?" />
          <small>{text.length}/800 characters · At least 10 characters</small>
        </div>
        <div className="za-field full"><PageButton primary>Submit review <Send size={13} /></PageButton></div>
      </form>
    </Modal>
  );
}

export function ReplacementModal({ order, onClose, onSubmit }: { order: StoreOrder; onClose: () => void; onSubmit: (draft: ReplacementDraft) => void }) {
  const [reason, setReason] = useState("Damaged on arrival");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  return (
    <Modal title="Request a replacement" onClose={onClose}>
      <form className="za-form-grid za-replacement-form" onSubmit={(event) => { event.preventDefault(); onSubmit({ reason, description, mediaFiles: files.map((f) => f.name) }); }}>
        <div className="za-field full">
          <label htmlFor="replacement-order-reference">Order reference</label>
          <input id="replacement-order-reference" value={`${order.id} · ${order.item}`} readOnly aria-readonly="true" />
          <small className="za-replacement-locked-note">This request is linked to the order you opened and cannot be changed.</small>
        </div>
        <div className="za-field full">
          <label htmlFor="replacement-reason">Reason</label>
          <select id="replacement-reason" required value={reason} onChange={(e) => setReason(e.target.value)}>
            <option>Damaged on arrival</option><option>Product fault</option><option>Wrong item received</option><option>Other eligible issue</option>
          </select>
        </div>
        <div className="za-field full">
          <label htmlFor="replacement-description">Describe the issue</label>
          <textarea id="replacement-description" required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Tell us what happened and when you first noticed it." />
        </div>
        <div className="za-field full">
          <label htmlFor="replacement-media">Photos or videos</label>
          <div className="za-replacement-media">
            <input id="replacement-media" type="file" accept="image/*,video/*" multiple onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
            <small>Add images or a short video to help the review team understand the issue.</small>
          </div>
          {files.length > 0 && <div className="za-replacement-file-list" aria-live="polite">{files.map((f) => <span key={`${f.name}-${f.lastModified}`}>{f.name}</span>)}</div>}
        </div>
        <div className="za-notice full"><RotateCcw size={14} />After you submit, a replacement order track will appear with request and approval updates before shipping milestones.</div>
        <div className="za-field full"><PageButton primary>Submit replacement request <ArrowRight size={13} /></PageButton></div>
      </form>
    </Modal>
  );
}
