import type { SpatialAnchor } from './CityTypes';
export type YardBox = {
    id: string;
    x: number;
    z: number;
    width: number;
    depth: number;
    rotation: number;
};
export type YardFence = {
    id: string;
    x: number;
    z: number;
    length: number;
    rotation: number;
};
export type IndustrialYardPlan = {
    anchor: {
        x: number;
        z: number;
        rotation: number;
    };
    buildings: YardBox[];
    fences: YardFence[];
    yard: {
        x: number;
        z: number;
        width: number;
        depth: number;
        rotation: number;
    };
};
/** Shared visual/physical plan for the fenced depot; its east driveway has no gate. */
export declare function createIndustrialYardPlan(anchor?: SpatialAnchor): IndustrialYardPlan | null;
export declare function industrialYardColliders(anchor?: SpatialAnchor): YardBox[];
//# sourceMappingURL=IndustrialYardLayout.d.ts.map