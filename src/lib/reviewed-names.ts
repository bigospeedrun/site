// The reviewed names of GitHub accounts for the build (profile-name.ts reviewedNames). It reads the note file itself, not a copy in
// src/data, so a new note needs no second file. Older bundles have no notes.
import {reviewedNames} from './profile-name';
const files = import.meta.glob('../../data/direct-notes.json', {eager: true, import: 'default'}) as Record<string, {notes: Parameters<typeof reviewedNames>[0]}>;
export default reviewedNames(files['../../data/direct-notes.json']?.notes ?? {});
