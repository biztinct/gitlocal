/** @odoo-module **/
import { ic } from "@pb_import_kit/js/import_icons";

const cache = new Map();

export function gsIcon(name, size = 16) {
    const key = name + ":" + size;
    if (!cache.has(key)) {
        cache.set(key, ic(name, size));
    }
    return cache.get(key);
}
