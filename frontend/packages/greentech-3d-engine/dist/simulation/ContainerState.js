import { fillBand } from '../core/Validation';
export class ContainerState {
    static band(fillPercent) { return fillBand(fillPercent); }
    static priority(fillPercent) { return fillPercent >= 85 ? 1 : 0; }
    static apply(container, fillPercent, at = new Date().toISOString()) {
        fillBand(fillPercent);
        return { ...container, fillPercent, priority: ContainerState.priority(fillPercent), history: [...(container.history ?? []), { at, event: 'fill-updated', fillPercent }] };
    }
}
//# sourceMappingURL=ContainerState.js.map