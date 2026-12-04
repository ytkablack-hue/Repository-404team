import type { ThreeEvent } from '@react-three/fiber';
import type { ObjectSelection } from '../types/EngineTypes';
export declare function useSelectableObject(object: ObjectSelection): {
    selected: boolean;
    hovered: boolean;
    onPointerDown: (event: ThreeEvent<PointerEvent>) => void;
    onPointerEnter: (event: ThreeEvent<PointerEvent>) => void;
    onPointerLeave: () => void;
};
//# sourceMappingURL=selection.d.ts.map