import type { StudyDrafts } from './studyDrafts';

export type DraftResult = 'saved' | 'conflict' | 'unavailable';

// Track the snapshot this editor actually opened. Saving a stale tab or completing
// a request must never blindly remove the newer draft observed in another tab.
export class DraftEdit<T> {
  private expected?: string;
  private store: StudyDrafts;
  private key: string;

  constructor(store:StudyDrafts, key:string) {
    this.store = store;
    this.key = key;
  }
  matches(store:StudyDrafts, key:string) {
    return this.store === store && this.key === key;
  }
  open() {
    const value = this.store.read<T>(this.key);
    this.expected = JSON.stringify(value);
    return value;
  }
  changed() {
    return JSON.stringify(this.store.read(this.key)) !== this.expected;
  }
  save(value:T | undefined, replace = false): DraftResult {
    const current = JSON.stringify(this.store.read(this.key));
    const next = JSON.stringify(value);
    if (current !== next) {
      if (!replace && current !== this.expected) return 'conflict';
      const ok = value === undefined ? this.store.remove(this.key) : this.store.write(this.key, value);
      if (!ok) return 'unavailable';
    }
    this.expected = next;
    return 'saved';
  }
}
