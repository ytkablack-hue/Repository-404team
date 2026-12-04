import type { ContainerObject, FillBand } from '../types/ObjectTypes';
export declare class ContainerState {
    static band(fillPercent: number): FillBand;
    static priority(fillPercent: number): number;
    static apply(container: ContainerObject, fillPercent: number, at?: string): ContainerObject;
}
//# sourceMappingURL=ContainerState.d.ts.map