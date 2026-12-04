import type { CityLayout } from './CityTypes';
/** Deterministic scenery draft. The app persists this exact layout to the backend before rendering it. */
export declare function generateCityLayout(seed: number): CityLayout;
export declare function ProceduralCity({ layout }: {
    layout: CityLayout | null | undefined;
}): import("react").JSX.Element | null;
//# sourceMappingURL=ProceduralCity.d.ts.map