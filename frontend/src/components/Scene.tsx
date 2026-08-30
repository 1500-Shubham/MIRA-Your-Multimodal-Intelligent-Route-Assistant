// The background globe. It is decorative, but it reports what the graph is doing through colour and speed.
import { useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Points, PointMaterial, Stars } from '@react-three/drei'
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing'
import * as THREE from 'three'
import type { Phase } from '../store/useChat'

const MOODS: Record<string, { color: string; spin: number; pulse: number }> = {
  idle: { color: '#4fd8ff', spin: 0.055, pulse: 0.02 },
  thinking: { color: '#5eead4', spin: 0.19, pulse: 0.07 },
  planning: { color: '#a78bfa', spin: 0.3, pulse: 0.1 },
  review: { color: '#fbbf24', spin: 0.1, pulse: 0.05 },
}

// points scattered evenly over a sphere with the golden-angle spiral
function useSpherePoints(count: number, radius: number) {
  return useMemo(() => {
    const positions = new Float32Array(count * 3)
    const golden = Math.PI * (3 - Math.sqrt(5))
    for (let i = 0; i < count; i++) {
      const y = 1 - (i / (count - 1)) * 2
      const r = Math.sqrt(Math.max(0, 1 - y * y))
      const theta = golden * i
      positions.set([Math.cos(theta) * r * radius, y * radius, Math.sin(theta) * r * radius], i * 3)
    }
    return positions
  }, [count, radius])
}

function Globe({ phase, busy }: { phase: Phase | null; busy: boolean }) {
  const group = useRef<THREE.Group>(null)
  const wire = useRef<THREE.LineSegments>(null)
  const dots = useRef<THREE.Points>(null)
  const rings = useRef<THREE.Group>(null)

  const positions = useSpherePoints(900, 2.05)
  const target = useRef(new THREE.Color(MOODS.idle.color))
  const current = useRef(new THREE.Color(MOODS.idle.color))
  const spin = useRef(MOODS.idle.spin)

  const wireGeometry = useMemo(() => new THREE.WireframeGeometry(new THREE.IcosahedronGeometry(2, 3)), [])
  const { pointer } = useThree()

  useFrame((_, delta) => {
    const mood = MOODS[phase ?? (busy ? 'thinking' : 'idle')] ?? MOODS.idle
    target.current.set(mood.color)
    current.current.lerp(target.current, Math.min(1, delta * 2.2))
    spin.current += (mood.spin - spin.current) * Math.min(1, delta * 1.8)

    const t = performance.now() / 1000

    if (group.current) {
      group.current.rotation.y += spin.current * delta
      // the globe leans toward the cursor rather than following it exactly
      group.current.rotation.x += (pointer.y * 0.24 - group.current.rotation.x) * Math.min(1, delta * 1.4)
      group.current.position.x += (pointer.x * 0.28 - group.current.position.x) * Math.min(1, delta * 1.4)
      const breathe = 1 + Math.sin(t * 1.15) * mood.pulse
      group.current.scale.setScalar(breathe)
    }

    if (wire.current) {
      const m = wire.current.material as THREE.LineBasicMaterial
      m.color.copy(current.current)
      m.opacity = 0.16 + Math.sin(t * 1.5) * 0.05
    }
    if (dots.current) {
      const m = dots.current.material as THREE.PointsMaterial
      m.color.copy(current.current)
    }
    if (rings.current) {
      rings.current.rotation.z -= spin.current * delta * 0.65
      rings.current.rotation.x += spin.current * delta * 0.22
    }
  })

  return (
    <group ref={group}>
      <lineSegments ref={wire} geometry={wireGeometry}>
        <lineBasicMaterial transparent opacity={0.18} color={MOODS.idle.color} />
      </lineSegments>

      <Points ref={dots} positions={positions} stride={3}>
        <PointMaterial transparent size={0.022} sizeAttenuation depthWrite={false} color={MOODS.idle.color} opacity={0.75} />
      </Points>

      {/* three tilted orbits standing in for routes between places */}
      <group ref={rings}>
        {[
          [0.35, 0, 0],
          [1.25, 0.5, 0.3],
          [-0.6, 1.1, -0.2],
        ].map((rot, i) => (
          <mesh key={i} rotation={rot as [number, number, number]}>
            <torusGeometry args={[2.5 + i * 0.32, 0.0045, 8, 220]} />
            <meshBasicMaterial transparent opacity={0.32 - i * 0.07} color={i === 1 ? '#a78bfa' : '#4fd8ff'} />
          </mesh>
        ))}
      </group>

      <mesh>
        <sphereGeometry args={[1.97, 48, 48]} />
        <meshBasicMaterial color="#050914" transparent opacity={0.82} />
      </mesh>
    </group>
  )
}

export default function Scene({ phase, busy }: { phase: Phase | null; busy: boolean }) {
  const reduced = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

  return (
    <div className="fixed inset-0 z-0" aria-hidden>
      <Canvas
        camera={{ position: [0, 0, 7.2], fov: 46 }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, powerPreference: 'high-performance' }}
        frameloop={reduced ? 'demand' : 'always'}
      >
        <Stars radius={70} depth={40} count={2200} factor={3.6} saturation={0} fade speed={0.5} />
        <Globe phase={phase} busy={busy} />
        <EffectComposer>
          <Bloom intensity={0.85} luminanceThreshold={0.12} luminanceSmoothing={0.42} mipmapBlur />
          <Vignette eskil={false} offset={0.24} darkness={0.9} />
        </EffectComposer>
      </Canvas>
    </div>
  )
}
