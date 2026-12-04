export type ModelRole = 'truck_default' | 'container_plastic' | 'container_paper' | 'container_glass' | 'factory_main' | 'warehouse_default' | string;
export declare class ModelRegistry {
    private roles;
    register(role: ModelRole, assetId: string, replace?: boolean): void;
    resolve(role: ModelRole): string | undefined;
    unregister(role: ModelRole): boolean;
    entries(): Array<[ModelRole, string]>;
}
//# sourceMappingURL=ModelRegistry.d.ts.map