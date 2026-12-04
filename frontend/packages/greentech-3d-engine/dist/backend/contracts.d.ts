export type PointDto = {
    id: string;
    name: string;
    material: string;
    fill_percent: number;
    mass_kg: number;
    trip_minutes: number;
    urgent?: boolean | null;
};
export type VehicleDto = {
    id: string;
    max_mass_kg: number;
    max_minutes: number;
    available: boolean;
};
export type ShiftDto = {
    state: string;
    completed: Array<{
        point_id: string;
        vehicle_id: string;
        actual_mass_kg: number | null;
        actual_minutes: number | null;
    }>;
};
export type DispatchPlan = {
    assignments: Record<string, string[]>;
    urgent_served: string[];
    total_mass_kg: number;
    vehicle_minutes: Record<string, number>;
    remaining_limits: Record<string, {
        mass_kg: number;
        minutes: number;
    }>;
    deferred: string[];
    rejection_reasons: Record<string, string[]>;
    objective: {
        urgent_count: number;
        total_mass_kg: number;
        total_minutes: number;
    };
};
//# sourceMappingURL=contracts.d.ts.map