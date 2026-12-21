# Minecraft Resource Calculator — Vercel edition

Flask calculator with an owner-only recipe editor. Recipes are stored in Neon PostgreSQL so they are not lost on serverless redeploys.

## Vercel deploy (free Hobby plan)
1. Create a free Neon PostgreSQL database at https://neon.tech and copy its connection string (ensure it uses SSL).
2. Import this repository into Vercel at https://vercel.com/new.
3. In Vercel Project → Settings → Environment Variables, add:
   - `DATABASE_URL`: Neon connection string
   - `SECRET_KEY`: long random secret
   - `ADMIN_USERNAME`: your private admin username
   - `ADMIN_PASSWORD`: a strong password (alternatively set `ADMIN_PASSWORD_HASH`)
4. Deploy. The schema is created automatically on first request.
5. Visit `/admin` to add recipes. Recipes saved there are public and used by calculator.

## Notes
- Item IDs must use namespace syntax such as `minecraft:andesite` or `create:cog`.
- Recipes that aren't registered are treated as raw materials.
- Free-tier hosting and database quotas/terms may change; check each provider's current plan.
- Never commit secrets to the Git repository.
