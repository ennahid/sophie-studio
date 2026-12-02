<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<div class="wrap section">
  <?php while (have_posts()) : the_post(); ?>
  <article <?php post_class('page-article narrow'); ?>>
    <header class="entry-header center">
      <h1 class="entry-title"><?php the_title(); ?></h1>
    </header>
    <div class="entry-content"><?php the_content(); ?></div>
  </article>
  <?php endwhile; ?>
</div>
<?php get_footer();
