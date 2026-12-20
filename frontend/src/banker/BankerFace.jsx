// The banker is drawn as SVG, so there is no 3D model or library to download.
const SPOKEN = {
  closed: <path d="M88 119h24" className="lip" />,
  open: <><ellipse cx="100" cy="120" rx="10" ry="8" className="mouth" /><path d="M93 124q7-4 14 0q-7 6-14 0" className="tongue" /></>,
  wide: <><path d="M86 115h28q-3 11-14 11t-14-11z" className="mouth" /><path d="M89 115h22v3H89z" className="teeth" /></>,
  round: <ellipse cx="100" cy="120" rx="6" ry="7" className="mouth" />,
  teeth: <><rect x="89" y="115" width="22" height="8" rx="4" className="mouth" /><path d="M91 116h18v3H91z" className="teeth" /></>,
}
const MOODS = {
  neutral: { brows: ['M72 77q8-5 16-1', 'M112 76q8-4 16 1'], mouth: <path d="M88 118q12 6 24 0" className="lip" /> },
  happy: {
    brows: ['M72 73q8-6 16-2', 'M112 71q8-4 16 2'],
    mouth: <><path d="M84 114h32q-3 14-16 14t-16-14z" className="mouth" /><path d="M87 114h26v4H87z" className="teeth" /></>,
  },
  caring: { brows: ['M72 79q8-5 16-6', 'M112 73q8 1 16 6'], mouth: <path d="M90 121q10-5 20 0" className="lip" /> },
  thinking: { brows: ['M72 78q8-3 16 0', 'M112 72q8-5 16 0'], mouth: <path d="M92 120q9 1 16-3" className="lip" /> },
}

export default function BankerFace({ mood, mouth }) {
  const { brows, mouth: restingMouth } = MOODS[mood]
  return (
    <svg className={`banker-face ${mood}`} viewBox="0 0 200 200" aria-hidden="true">
      <circle cx="100" cy="100" r="100" className="backdrop" />
      <clipPath id="banker-frame"><circle cx="100" cy="100" r="100" /></clipPath>
      <g clipPath="url(#banker-frame)">
        {/* Suit, shirt and tie */}
        <path d="M22 206q2-44 46-52l32-8 32 8q44 8 46 52z" className="suit" />
        <path d="M76 150l24 56 24-56-24-8z" className="shirt" />
        <path d="M94 161h12l-3 9 6 36H91l6-36z" className="tie" />
        <path d="M76 148l-12 12 14 12-6 8 26 26zM124 148l12 12-14 12 6 8-26 26z" className="lapel" />
        <path d="M78 147l22 14-13 11zM122 147l-22 14 13 11z" className="shirt" />

        <g className="head">
          <path d="M86 126h28v22l-14 12-14-12z" className="neck" />
          <circle cx="59" cy="94" r="8" className="skin" />
          <circle cx="141" cy="94" r="8" className="skin" />
          <path d="M60 74q0-32 40-32t40 32v24q0 40-40 40T60 98z" className="skin" />
          {/* Short beard and a modern side-swept cut */}
          <path d="M60 96q4 12 14 14 12-7 26-7t26 7q10-2 14-14v4q0 40-40 40t-40-40z" className="beard" />
          <path d="M82 119q0-9 18-9t18 9-18 12-18-12z" className="skin" />
          <path d="M58 86q-6-30 8-42 10-18 42-16 34 0 36 30 1 16-2 28-4-20-12-26-28 6-52-4-16 8-20 30z" className="hair" />

          <path d={brows[0]} className="brow" />
          <path d={brows[1]} className="brow" />
          <g className="eyes">
            <ellipse cx="81" cy="91" rx="6" ry="5" className="eye" /><ellipse cx="119" cy="91" rx="6" ry="5" className="eye" />
            <g className="pupils"><circle cx="81" cy="91" r="3.4" /><circle cx="119" cy="91" r="3.4" /></g>
          </g>
          <path d="M67 82h27v13q0 7-7 7H74q-7 0-7-7zM106 82h27v13q0 7-7 7h-13q-7 0-7-7zM94 88q6-3 12 0" className="glasses" />
          <path d="M100 93q-5 10 1 11" className="nose" />
          {mouth === 'rest' ? restingMouth : SPOKEN[mouth]}
        </g>
      </g>
    </svg>
  )
}
