const windows = (x: number, count: number, y: number) =>
  Array.from({ length: count }, (_, i) => <rect key={`${x + i * 44} ${y}`} x={x + i * 44} y={y} width="24" height="34" rx="2" />);

/** A school on an early morning, with some lights already on. Decoration only. */
export function SchoolPicture() {
  return (
    <svg className="school" viewBox="0 0 720 400" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">
      <circle cx="548" cy="156" r="44" fill="#f2b544" />
      <path d="M0 262C90 208 170 214 262 246S470 214 560 232s120 6 160-14v182H0Z" fill="#1c4b40" />
      <g fill="#2b6656">
        <path d="M96 330h8v-60h-8zM622 334h8v-66h-8z" fill="#17413a" />
        <ellipse cx="100" cy="244" rx="38" ry="48" />
        <ellipse cx="626" cy="238" rx="44" ry="54" />
        <ellipse cx="42" cy="286" rx="34" ry="36" fill="#245a4c" />
        <ellipse cx="686" cy="290" rx="36" ry="38" fill="#245a4c" />
      </g>
      <g>
        <path d="M150 222h420v118H150z" fill="#e6f0ec" />
        <path d="M142 210h436v14H142z" fill="#c8dbd3" />
        <path d="M150 278h420v5H150z" fill="#c8dbd3" />
        <path d="M296 172h128v168H296z" fill="#fff" />
        <path d="M282 174 360 122l78 52z" fill="#c94a55" />
        <path d="M288 172h144v8H288z" fill="#a93843" />
      </g>
      <g fill="#2f6f8f">
        {windows(166, 3, 234)}
        {windows(442, 3, 234)}
        {windows(166, 3, 294)}
        {windows(442, 3, 294)}
      </g>
      <g fill="#f7cf74" stroke="#f7cf74">
        <rect x="210" y="234" width="24" height="34" rx="2" />
        <rect x="486" y="294" width="24" height="34" rx="2" />
        <rect x="530" y="234" width="24" height="34" rx="2" />
      </g>
      <circle cx="360" cy="206" r="17" fill="#e6f0ec" stroke="#12372f" strokeWidth="3" />
      <path d="M360 196v10l7 5" fill="none" stroke="#12372f" strokeWidth="3" strokeLinecap="round" />
      <path d="M332 340v-62a28 28 0 0 1 56 0v62z" fill="#12372f" />
      <path d="M360 252v88" stroke="#e6f0ec" strokeWidth="2" />
      <path d="M314 244v96M406 244v96" stroke="#c8dbd3" strokeWidth="8" />
      <g className="flag">
        <path d="M360 122V72" stroke="#e6f0ec" strokeWidth="4" strokeLinecap="round" />
        <path d="M362 74c16-8 26 8 44 0v26c-18 8-28-8-44 0z" fill="#f2b544" />
      </g>
      <path d="M0 338h720v62H0z" fill="#0d2a24" />
      <path d="M322 340h76l54 60H268z" fill="#c8dbd3" />
      <path d="M342 340h36l14 60h-64z" fill="#e6f0ec" />
      <g fill="#2b6656">
        <path d="M150 340a18 18 0 0 1 36 0 18 18 0 0 1 36 0 18 18 0 0 1 36 0zM462 340a18 18 0 0 1 36 0 18 18 0 0 1 36 0 18 18 0 0 1 36 0z" />
      </g>
    </svg>
  );
}
