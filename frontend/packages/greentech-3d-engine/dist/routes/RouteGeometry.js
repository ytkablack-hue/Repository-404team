import { CatmullRomCurve3, Vector3 } from 'three';
/** Rounds road corners with a small fillet so both the line and vehicle stay in the road corridor. */
export function smoothRoutePoints(points, radius = 2.1, pinned = []) {
    if (points.length < 3)
        return points.map(point => new Vector3(point.x, point.y, point.z));
    const result = [new Vector3(points[0].x, points[0].y, points[0].z)];
    for (let index = 1; index < points.length - 1; index++) {
        const previous = points[index - 1], corner = points[index], next = points[index + 1];
        if (pinned.some(point => Math.hypot(point.x - corner.x, point.z - corner.z) < .05)) {
            result.push(new Vector3(corner.x, corner.y, corner.z));
            continue;
        }
        const incoming = new Vector3(corner.x - previous.x, 0, corner.z - previous.z), outgoing = new Vector3(next.x - corner.x, 0, next.z - corner.z);
        const inLength = incoming.length(), outLength = outgoing.length();
        if (inLength < .01 || outLength < .01)
            continue;
        incoming.normalize();
        outgoing.normalize();
        const dot = incoming.dot(outgoing);
        if (Math.abs(dot) > .985) {
            result.push(new Vector3(corner.x, corner.y, corner.z));
            continue;
        }
        const trim = Math.min(radius, inLength * .28, outLength * .28), entry = new Vector3(corner.x - incoming.x * trim, corner.y, corner.z - incoming.z * trim), exit = new Vector3(corner.x + outgoing.x * trim, corner.y, corner.z + outgoing.z * trim);
        if (result[result.length - 1].distanceTo(entry) > .01)
            result.push(entry);
        for (let step = 1; step <= 8; step++) {
            const t = step / 8, one = 1 - t;
            result.push(new Vector3(one * one * entry.x + 2 * one * t * corner.x + t * t * exit.x, one * one * entry.y + 2 * one * t * corner.y + t * t * exit.y, one * one * entry.z + 2 * one * t * corner.z + t * t * exit.z));
        }
    }
    const last = points[points.length - 1];
    result.push(new Vector3(last.x, last.y, last.z));
    return result;
}
export function createRouteCurve(points, pinned = []) { const smooth = smoothRoutePoints(points, 2.1, pinned); return smooth.length >= 2 ? new CatmullRomCurve3(smooth, false, 'centripetal') : null; }
//# sourceMappingURL=RouteGeometry.js.map