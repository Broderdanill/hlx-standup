export const F = { id: 379, display: 1, created: 3, by: 2, key: 536870913, name: 536870914, category: 536870915, scope: 536870916, json: 536870917, version: 536870918, enabled: 536870919 };
export interface Row {
    record?: string;
    nativeRevision?: string;
    legacyRaw?: string;
    id: string;
    display: string;
    created: any;
    by: string;
    key: string;
    name: string;
    category: string;
    scope: string;
    payload: any;
    raw: string;
    version: number;
    enabled: string;
}
export function val(row: any, id: number): any {
    let v = typeof row?.getFieldValue === 'function' ? row.getFieldValue(id) : undefined;
    if (v === undefined || v === null) {
        v = row?.[id];
        for (const fields of [row?.fieldInstances, row?.fieldValues, row?.values, row?.fields]) {
            if (v !== undefined && v !== null)
                break;
            if (Array.isArray(fields))
                v = fields.find((f: any) => Number(f?.fieldId ?? f?.id ?? f?.fieldDefinitionId) === id);
            else
                v = fields?.[id];
        }
    }
    return v && typeof v === 'object' && 'value' in v ? v.value : v;
}
export function parseRow(r: any, native?: any, record?: string, revision?: string): Row { const get = (id: number) => String(val(r, id) ?? ''); const payload = native === undefined ? JSON.parse(get(F.json)) : native; const raw = JSON.stringify(payload); return { record, nativeRevision: revision, legacyRaw: get(F.json), id: get(F.id), display: get(F.display), created: val(r, F.created), by: get(F.by), key: get(F.key), name: get(F.name), category: get(F.category), scope: get(F.scope), payload, raw, version: Number(val(r, F.version) || 1), enabled: get(F.enabled) }; }
export function dateMs(v: any) {
    if (typeof v === 'number' || /^\d+$/.test(String(v))) {
        const n = Number(v);
        return n < 1e12 ? n * 1000 : n;
    }
    return Date.parse(String(v));
}
export function scopeQuery(key: string) {
    if (!/^[A-Za-z0-9_-]{1,90}$/.test(key))
        throw Error('Invalid scope key');
    return `'${F.scope}' = "${key}"`;
}
// Only evaluated login values; never accept an unresolved keyword or a placeholder.
export function loginValue(v: unknown): string {
    if (typeof v !== 'string')
        return '';
    const s = v.trim();
    return s && s.length <= 150 && !s.includes('$') && !/[\u0000-\u001f]/.test(s) ? s : '';
}
// Scope is an index/bucket, NOT authorization. Submitter must also match exactly.
export function preferenceScope(login: string): string {
    let h = 2166136261;
    for (let i = 0; i < login.length; i++)
        h = Math.imul(h ^ login.charCodeAt(i), 16777619);
    return 'PREF-' + (h >>> 0).toString(16).padStart(8, '0');
}
export function stableValue(x: any): string { const normalize = (v: any): any => Array.isArray(v) ? v.map(normalize) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map(k => [k, normalize(v[k])])) : v; return JSON.stringify(normalize(x)); }
