import { type ReactNode } from 'react';
import { Engine } from './Engine';
import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes';
export declare function EngineProvider({ engine, children }: {
    engine: Engine;
    children: ReactNode;
}): import("react").JSX.Element;
export declare function useEngine(): Engine;
export declare function useOptionalEngine(): Engine | null;
export declare function EngineCanvas({ engine, data, className, style, onObjectSelect }: {
    engine: Engine;
    data: EnterpriseSceneData;
    className?: string;
    style?: React.CSSProperties;
    onObjectSelect?: (object: ObjectSelection | null) => void;
}): import("react").JSX.Element;
//# sourceMappingURL=EngineContext.d.ts.map