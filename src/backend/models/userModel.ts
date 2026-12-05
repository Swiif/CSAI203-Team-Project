import { Pool } from 'pg';
import dotenv from 'dotenv';
import path from 'path';

dotenv.config({ path: path.resolve(__dirname, '../../../.env') });

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

export interface User {
  user_id: number;
  full_name: string;
  email: string;
  password_hash: string;
  role: 'instructor' | 'student';
  created_at?: Date;
}

export const createUser = async (
  fullName: string,
  email: string,
  passwordHash: string,
  role: 'instructor' | 'student'
): Promise<User> => {
  const result = await pool.query(
    'INSERT INTO users (full_name, email, password_hash, role) VALUES ($1, $2, $3, $4) RETURNING *',
    [fullName, email, passwordHash, role]
  );
  return result.rows[0];
};

export const findUserByEmail = async (email: string): Promise<User | null> => {
  const result = await pool.query('SELECT * FROM users WHERE email = $1', [email]);
  return result.rows[0] || null;
};

export const findUserById = async (userId: number): Promise<User | null> => {
  const result = await pool.query(
    'SELECT user_id, full_name, email, role, created_at FROM users WHERE user_id = $1',
    [userId]
  );
  return result.rows[0] || null;
};
