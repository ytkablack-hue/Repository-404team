export type CityInstance = {
    id: string;
    type: string;
    x: number;
    y: number;
    z: number;
    rotation: number;
    sx: number;
    sy: number;
    sz: number;
    color: string;
    metadata?: Record<string, unknown>;
};
export type CityLayout = {
    seed: number;
    bounds_radius: number;
    roads: CityInstance[];
    sidewalks: CityInstance[];
    buildings: CityInstance[];
    parks: CityInstance[];
    tree_trunks: CityInstance[];
    tree_crowns: CityInstance[];
    lamps: CityInstance[];
};
export type SpatialAnchor = {
    id: string;
    type: string;
    x: number;
    y: number;
    z: number;
    rotation: number;
    metadata?: Record<string, unknown>;
};
//# sourceMappingURL=CityTypes.d.ts.map