/**
 * Resolve the hourly rate of a teacher for a specific subject.
 * Falls back to the teacher's default hourly rate if no custom pricing is specified or the subject is not found.
 */
export function getSubjectRate(teacher: any, subjectName: string): number {
  if (!teacher) return 0;
  const normalizedSubject = (subjectName || '').trim().toLowerCase();
  
  if (teacher.subjectPrices && typeof teacher.subjectPrices === 'object') {
    // Look up case-insensitively
    const matchKey = Object.keys(teacher.subjectPrices).find(
      k => k.trim().toLowerCase() === normalizedSubject
    );
    if (matchKey) {
      const customPrice = teacher.subjectPrices[matchKey];
      if (customPrice !== undefined && customPrice !== null && customPrice !== '') {
        return Number(customPrice);
      }
    }
  }
  
  return Number(teacher.hourlyRate);
}
