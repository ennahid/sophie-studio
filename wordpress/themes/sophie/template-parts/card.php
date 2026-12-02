<?php
/** A post card. $args: size ('sophie-card'|'sophie-hero'), excerpt (bool), eager (bool), sizes (string). */
if (!defined('ABSPATH')) { exit; }
$size = $args['size'] ?? 'sophie-card';
?>
<article <?php post_class('card' . ($size === 'sophie-hero' ? ' card-hero' : '')); ?>>
  <a class="card-media" href="<?php the_permalink(); ?>" tabindex="-1" aria-hidden="true">
    <?php sophie_card_image($size, $args['sizes'] ?? '(max-width: 600px) 100vw, 400px', !empty($args['eager'])); ?>
  </a>
  <div class="card-body">
    <?php sophie_kicker(); ?>
    <h3 class="card-title"><a href="<?php the_permalink(); ?>"><?php the_title(); ?></a></h3>
    <?php if (!empty($args['excerpt'])) : ?><p class="card-excerpt"><?php echo esc_html(wp_strip_all_tags(get_the_excerpt())); ?></p><?php endif; ?>
  </div>
</article>
