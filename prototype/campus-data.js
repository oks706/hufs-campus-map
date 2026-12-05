// 시제품용 캠퍼스 데이터입니다. SPEC.md 6장(2026-10-28 조사)에서 옮겨 왔고, 층수는 건축물대장(data/building-register.json)을 따릅니다.
// 층수나 운영시간을 고칠 때는 SPEC.md와 이 파일을 함께 고치세요.
//
// 건물: floors = 지상 층수, basement = 지하 층수, estimated = 층수를 확인하지 못해 추정한 값,
//       no = 학교 건물번호(강의실 번호의 첫 자리), osm = data/osm-buildings.geojson의 osm_id (첫 번째가 대표 건물)
// 식당: hours의 각 항목은 [시작, 끝] 목록입니다. [] = 그날 운영 안 함, null = 운영 정보 미확인
//       friday가 있으면 금요일에 weekday 대신 씁니다. 모두 학기 중 기준입니다.
window.CAMPUS = {
  buildings: [
    { id: 'baeknyeon', name: '백년관', en: 'Centennial Complex', no: 0, osm: ['way/468432118'], floors: 11, basement: 1 },
    { id: 'eomun', name: '어문학관', en: 'Language & Literature Building', no: 1, osm: ['way/468432110'], floors: 5, note: '1층이 반지하형이라 로비는 2층입니다.' },
    { id: 'gyoyang', name: '교양관', en: 'Liberal Arts Building', no: 2, osm: ['way/468432113'], floors: 5, basement: 1 },
    { id: 'jayeon', name: '자연과학관', en: 'Natural Science Building', no: 3, osm: ['way/468432119'], floors: 5, basement: 1 },
    { id: 'inmun', name: '인문경상관', en: 'Humanities, Economics & Business Building', no: 4, osm: ['way/468432109'], floors: 4, basement: 1 },
    { id: 'gonghak', name: '공학관', en: 'Engineering Building', no: 5, osm: ['way/468432114'], floors: 5, basement: 1 },
    { id: 'haksaeng', name: '학생회관', en: 'Student Hall', no: 6, osm: ['way/468432116'], floors: 4, basement: 1 },
    { id: 'library', name: '도서관', en: 'University Library', no: 7, osm: ['way/468432115'], floors: 4, basement: 1 },
    { id: 'husaeng', name: '후생관', en: 'HUFS Community Center', osm: ['way/468432117'], floors: 4, basement: 1, note: '4층은 소극장(강당)입니다.' },
    { id: 'wangsan', name: '왕산문화예술관', en: 'Wangsan Culture & Art Hall', osm: ['way/468432123'], floors: 4, estimated: true },
    { id: 'changup', name: '창업보육센터', en: 'Business Incubation Center', osm: ['way/1436367115'], floors: 4, basement: 1 },
    { id: 'gukje', name: '국제사회교육원', en: 'Global Leadership Academy', osm: ['way/468432121'], floors: 5, basement: 1 },
    { id: 'dorm2', name: '제2기숙사', en: 'HUFS Dormitory 2', osm: ['way/1436367102', 'way/468432127'], floors: 9, note: 'A동 11층, B·C·D동 9층입니다. 기숙사식당은 식당동(Gaon Plaza) 1층에 있습니다.' },
    { id: 'dorm1', name: '제1기숙사', en: 'HUFS Dormitory 1', osm: ['way/468432125', 'way/468432126'], floors: 5, basement: 1, note: '두 동 중 한 동은 4층입니다.' },
    { id: 'gyosu', name: '교수연구동', en: '', osm: ['way/468432124'], floors: 4, basement: 1 },
    { id: 'sehyang', name: '세향관', en: '', osm: ['way/468432120'], floors: 3, estimated: true },
    { id: 'saenghwal', name: '생활관', en: '', osm: ['way/468432122'], floors: 6, basement: 1, note: '국제사회교육원 생활관입니다. 1층 식당(지금 운영하는지 미확인), 2~6층 침실' },
  ],
  restaurants: [
    { name: '한그릇 식당', building: 'husaeng', floor: 1, hours: { weekday: [['10:30', '14:30']], weekend: [] }, note: '셀프조리 09:00–14:30, 저녁 없음' },
    { name: '바비든든', building: 'husaeng', floor: 1, hours: { weekday: [['08:30', '18:00']], weekend: null }, note: '컵밥, 주문 마감 17:30(금 17:00)' },
    { name: '외대한상 식당', building: 'husaeng', floor: 2, hours: { weekday: [['11:10', '13:10'], ['17:30', '18:30']], weekend: [] }, note: '10/24~11/22 주말 12:30–16:30 간식류 임시 운영' },
    { name: '맘스터치', building: 'husaeng', floor: 3, hours: { weekday: [['10:30', '18:00']], weekend: null }, note: '주문 마감 17:30' },
    { name: '까르보네', building: 'eomun', floor: 1, hours: { weekday: [['09:30', '17:00']], weekend: null }, note: '파스타, 주문 마감 16:30' },
    { name: '아리랑덮밥', building: 'eomun', floor: 1, hours: { weekday: [['09:00', '17:00']], weekend: null }, note: '주문 마감 16:30' },
    { name: '헬로밀', building: 'eomun', floor: 1, hours: { weekday: [['08:30', '16:00']], weekend: null }, note: '토스트, 샌드위치' },
    {
      name: '기숙사식당', building: 'dorm2', floor: 1,
      hours: {
        weekday: [['08:00', '09:10'], ['11:40', '13:10'], ['17:30', '18:50']],
        friday: [['08:00', '09:10'], ['11:40', '13:10'], ['17:30', '18:30']],
        weekend: [['11:40', '13:10'], ['17:30', '18:30']],
      },
      note: 'G동(Gaon Plaza) 1층',
    },
  ],
};
