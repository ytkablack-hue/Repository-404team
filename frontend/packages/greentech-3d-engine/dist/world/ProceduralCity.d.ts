type Instance = {
    x: number;
    y: number;
    z: number;
    sx: number;
    sy: number;
    sz: number;
    color: string;
};
type Layout = {
    roads: Instance[];
    sidewalks: Instance[];
    buildings: Instance[];
    parks: Instance[];
    treeTrunks: Instance[];
    treeCrowns: Instance[];
    lamps: Instance[];
};
export declare function generateCityLayout(seed: number): Layout;
export declare function ProceduralCity({ seed }: {
    seed: number;
}): import("react").JSX.Element;
export {};
//# sourceMappingURL=ProceduralCity.d.ts.map